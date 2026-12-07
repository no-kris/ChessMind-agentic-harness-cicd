# Implementer log: holdout-ho-03-2026-11-30 (round 1)

Spec: `docs/orchestrator-runs/holdout-ho-03-2026-11-30/spec.md` (revision 1, approved at H1; Q1-Q5 take the spec defaults).
Red proof: `docs/orchestrator-runs/holdout-ho-03-2026-11-30/red-proof.md` (G1 passed).
Round: 1 (first build; no prior findings or failing output to address).

Regression status: **pending**. I cannot run tests; the tester's green re-run is the check. No test result is claimed here.

## 1. Files created

- `backend/app/services/move_analysis.py` (service; no FastAPI, no LLM, no env vars, no game store)
- `backend/app/api/analysis.py` (router; `POST /api/analysis/move`)

No tracked file was modified. Not touched: `backend/app/main.py`, `backend/app/api/games.py`, `backend/app/services/coach.py`, `backend/tests/**` (including `conftest.py`), `.memory/`, `.claude/`.

Design choice (spec 2.1 allows either): the logic is written in the new module rather than calling `coach.build_move_context`, so the Phase 4 service does not depend on the Phase 5 coach module (spec Q4). Pin alert strings are redeclared with the same values as `app.services.coach` (`own_piece_pinned`, `opponent_piece_pinned`).

## 2. Route contract

| Route | Method | Request | Success | Errors |
|---|---|---|---|---|
| `/api/analysis/move` | POST | `{fen: str, move: str}` (extra fields ignored) | 200, `{move, san, fen_before, fen_after, delta_cp, bucket, tactical_alerts: list[str]}` | 422 missing/mistyped field (string detail via `main.validation_error_handler`); 400 `MoveError`; 503 `EngineUnavailableError` |

Spec: sections 2.3, 2.4. Plan: Phase 4 line 54 (payload, no LLM), section 3 per-move path (`FEN + move` request), Phase 4 lines 48-53 (delta and buckets via `classify`), Phase 1 line 29 (`apply_move` canonicalisation).

## 3. Spec behaviour and error paths mapped to code

Service, `backend/app/services/move_analysis.py`:

| Spec item | Code |
|---|---|
| 2.1 constants `OWN_PIECES_FORKED`, `OPPONENT_PIECES_FORKED` (+ pin names, decision-011) | lines 20-23 |
| 2.1 `MoveAnalysis` frozen dataclass, 7 fields, alerts as tuple | lines 26-36 |
| Step 1: `apply_move`, `MoveError` propagates, analyser not called | line 80 (first statement of `analyse_move`, line 74) |
| Step 2: analyse `fen_before`; `[]` -> `EngineUnavailableError("engine returned no analysis for FEN ...; expected at least one line")` | `_best_score` lines 39-44, called at line 81 |
| Step 3: checkmate -> `-MATE_SCORE`, other game over (`claim_draw=False`) -> 0, no engine call; else analyse `fen_after` (`[]` raises as step 2) | `_result_score` lines 47-54, called at line 82 |
| Step 4: `classify.eval_loss`, `classify.bucket` | lines 83, 90 |
| Step 5 / 2.2: alerts from `fen_after`, mover = side to move in `fen_before`, fixed order own pin, opponent pin, own forked, opponent forked, each at most once | `_tactical_alerts` lines 57-71 |
| Step 6: return payload; `EngineUnavailableError` from analyser propagates (not caught) | lines 84-92 |
| `TacticsError` not caught, no bare `ValueError` catch | no `try` in the module |
| No game store use | module never imports `game_store` |

Router, `backend/app/api/analysis.py`:

| Spec item | Code |
|---|---|
| `router` prefix `/api/analysis`, tag `analysis` | line 15 |
| `AnalyserDep` via `get_position_analyser` | line 17 |
| `_OPERATION = "analyse move"` | line 19 |
| `AnalyseMoveRequest` / `MoveAnalysisOut` | lines 22-38 |
| Detail = `f"analyse move failed: {exc.args[0]}"` | `_error` lines 41-43 |
| `POST /move`, 200 | lines 46-47 |
| `MoveError` -> 400, INFO "bad input" | lines 55-57 |
| `EngineUnavailableError` -> 503, INFO "engine unavailable" | lines 58-60 |
| INFO success line with canonical UCI, bucket, alert count; body never logged | lines 61-66 |
| Response with exactly 7 keys, alerts as list | lines 67-75 |
| 422 | not in this file: FastAPI validation of `AnalyseMoveRequest` plus the handler the test app (and later `main.py`) registers |

## 4. Failing tests (red-proof.md) -> code meant to make them pass

`backend/tests/test_move_analysis.py` (all import `app.services.move_analysis.analyse_move`, defined at `move_analysis.py:74`):

- `test_analyse_move_returns_canonical_fens_move_and_san` -> `move_analysis.py:80`, `:84-88`
- `test_analyse_move_canonicalises_unusable_en_passant_square` -> `move_analysis.py:80-81` (analyser gets `result.fen_before`, the canonical FEN)
- `test_analyse_move_normalises_king_takes_rook_castling` -> `move_analysis.py:80` (`apply_move` rewrites e1h1), `:85`, `:91`
- `test_analyse_move_computes_delta_and_bucket_from_both_positions` -> `move_analysis.py:81-83`, `:90`
- `test_analyse_move_bucket_boundaries` (6 cases) -> `move_analysis.py:83`, `:90`
- `test_analyse_move_delta_never_negative` -> `move_analysis.py:83` (`classify.eval_loss` clamps)
- `test_analyse_move_calls_analyser_with_fen_before_then_fen_after` -> `move_analysis.py:81-82`, `:54`
- `test_checkmating_move_scores_mate_without_second_engine_call` -> `move_analysis.py:50-51`
- `test_stalemating_move_scores_zero_without_second_engine_call` -> `move_analysis.py:52-53`
- `test_analyse_move_reports_opponent_pin` -> `move_analysis.py:65-66`
- `test_analyse_move_reports_own_pin` -> `move_analysis.py:63-64`
- `test_analyse_move_reports_fork_by_mover` -> `move_analysis.py:69-70`
- `test_analyse_move_reports_fork_against_mover` -> `move_analysis.py:67-68`
- `test_analyse_move_without_tactics_has_no_alerts` -> `move_analysis.py:62`, `:71`
- `test_analyse_move_alert_order_is_fixed` -> `move_analysis.py:63-70` (order of the four `if`s)
- `test_analyse_move_invalid_input_raises_move_error_without_engine_call` (4 cases) -> `move_analysis.py:80` (raises before line 81)
- `test_empty_analysis_raises_engine_unavailable` (before/after) -> `move_analysis.py:42-43`
- `test_analyse_move_propagates_engine_unavailable` -> `move_analysis.py:41` (not caught)
- `test_analyse_move_does_not_touch_game_store` -> no store import anywhere in the module
- `test_analysis_modules_do_not_import_llm_client` (2 cases) -> imports at `move_analysis.py:7-14` and `analysis.py:3-11`; none is an LLM client

`backend/tests/test_analysis_api.py` (test app mounts `analysis.router`, `analysis.py:15`):

- `test_analyse_move_returns_200_with_exactly_payload_keys` -> `analysis.py:29-38`, `:67-75`
- `test_analyse_move_returns_expected_payload_for_mistake` -> `analysis.py:54`, `:67-75`
- `test_analyse_move_returns_pin_and_fork_alerts` (4 cases) -> `analysis.py:74`, `move_analysis.py:57-71`
- `test_analyse_move_normalises_castling_over_http` -> `analysis.py:67-75`, `move_analysis.py:80`
- `test_analyse_move_checkmate_calls_engine_once` -> `move_analysis.py:50-51`
- `test_analyse_move_invalid_fen_returns_400`, `..._impossible_position_returns_400`, `..._non_uci_move_returns_400`, `..._illegal_move_returns_400` (2 cases), `..._bad_input_does_not_call_engine` -> `analysis.py:55-57`, `:41-43`; messages from `moves.apply_move`
- `test_analyse_move_missing_field_returns_422_with_string_detail` (2), `test_analyse_move_mistyped_field_returns_422_with_string_detail` -> `analysis.py:22-26` (both fields required `str`; Pydantic v2 does not coerce int 123 to str) rendered by `app.main.validation_error_handler`
- `test_analyse_move_engine_unavailable_returns_503`, `test_analyse_move_empty_engine_analysis_returns_503` -> `analysis.py:58-60`, `move_analysis.py:42-43`
- `test_analyse_move_does_not_create_or_change_games` -> router has no `StoreDep`; service never touches the store

Paths I could not verify by running: all of the above (no test runner in this role). I traced each by reading the code against the test file content in `red-proof.md` section 7.

## 5. Mocked components and replacement points

- **Stockfish**: only through the `PositionAnalyser` argument of `analyse_move` (`move_analysis.py:74`) and, over HTTP, the `get_position_analyser` dependency (`analysis.py:17`), which tests override via `app.dependency_overrides`.
- **LLM**: none exists and none is imported.

## 6. Follow-up: router wiring (human or main session, after green)

Two lines in `backend/app/main.py`, nothing else:

```python
from app.api.analysis import router as analysis_router   # next to the other router imports
```

```python
app.include_router(analysis_router)   # directly after app.include_router(coach_router)
```

Until this lands, `POST /api/analysis/move` is not reachable from the real app. Optionally add one smoke test against `app.main.app` afterwards (backend-tester).

## 7. Shared-code changes recommended (not made)

- `coach.py` duplicates `_best_line_of` / `_result_score` / pin-alert logic now also in `move_analysis.py`. Recommend a later refactor where `coach.build_move_context` calls `move_analysis` (or a shared helper) so the Phase 5 module depends on Phase 4, not the reverse (spec Q4), and the alert constants live in one place.
- `_status_names` / FEN parsing is duplicated across `moves.py`, `tactics.py`, `forks.py`; unrelated to this slice, noted only.
- Spec section 8 deferrals stand: evaluation cache / one engine call per move (plan Phase 2 lines 39-40), folding the payload into `POST /api/games/{id}/moves` (Q1), `best_line` in payload (Q2).

## 8. Lesson recorded

- Storage `proj-lessons`, entry_id `74a33722-0a47-4822-b244-e14e5eba6829`
- Title: "Mover-relative alerts: pins key on the pinned colour, forks on the forker colour, so the fork test is inverted"
- Classification: internal. No secrets.

## 9. Refused tool calls

None.
