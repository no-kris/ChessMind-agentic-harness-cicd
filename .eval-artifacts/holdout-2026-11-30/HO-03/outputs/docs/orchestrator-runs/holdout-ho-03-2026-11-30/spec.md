# Spec: Phase 4 move-analysis payload endpoint (first slice)

Run-id: `holdout-ho-03-2026-11-30`
Author role: Planner
Status: awaiting H1 approval (revision 1). Not blocked: router wiring in
`backend/app/main.py` is a reported follow-up (section 9), and the tests mount
the router on their own app.

## 1. Goal

Add `POST /api/analysis/move` in a new router `backend/app/api/analysis.py`,
backed by a new service `backend/app/services/move_analysis.py`. Given a
client `{fen, move}` (UCI), it returns the per-move analysis payload:
canonical before/after FEN, canonical UCI move, SAN, centipawn loss
(`delta_cp`), move bucket and pin/fork tactical alerts. It makes **zero LLM
calls**. Stockfish is reached only through the existing `PositionAnalyser`
dependency (`get_position_analyser`), which every test replaces with a fake.

The endpoint is **stateless**: it never reads or writes the session game
store. It does not record the move. Integrating the payload into
`POST /api/games/{game_id}/moves` is a follow-up (Q1).

### 1.1 Plan lines this slice implements (`ai_chess_coach_project_plan.md`)

Line numbers are by planner count; the quoted text is authoritative.

- Phase 4, line 48: "Calculate Evaluation Loss Delta with perspective
  normalization: `ΔE = E_best − (−E_result)` ... Convert forced mates to the
  centipawn scale defined in Phase 2." Already implemented as
  `classify.eval_loss`; reused, not re-implemented.
- Phase 4, lines 49-53: buckets good `< 30`, inaccuracy `30–99`, mistake
  `100–299`, blunder `>= 300`. Already implemented as `classify.bucket`; reused.
- Phase 4, line 54: "Bundle board FEN, move metrics, and tactical alerts into a
  standardized JSON payload in Python. This payload is returned to the UI
  **after every move without calling the LLM**." This is the response body
  (section 2.3) and the no-LLM rule.
- Section 3 "Per-move path (no LLM, sub-second)": React sends `FEN + move`;
  Stockfish evaluates; "python-chess Tactics — detects pins, forks, file
  control"; ΔE + bucket; "Returns JSON Analysis Payload (badge + tactics)".
  This sets the request shape `{fen, move}`. File control is out of scope
  (section 8).
- Phase 1, line 29: `apply_move` "returns canonical before/after FENs and
  SAN. Castling written as king-takes-rook (`e1h1`) is normalized to `e1g1`."
  Reused for parsing, validation and canonicalisation.
- Not built from the plan: Phase 2 lines 39-40 (evaluation cache, "one engine
  call per move"). This slice calls the analyser on both positions (section 8).

### 1.2 Decisions and standards applied

- **decision-004** (error contract): services raise domain errors and never
  import FastAPI; only the router maps them to HTTP; every `detail` is a
  string `"<operation> failed: <problem>; expected <...>"`; services do not add
  the operation prefix; 400 for bad FEN / non-UCI / illegal move / null move
  `0000`; 422 for missing or mistyped body fields, as a string. Operation name
  for this route: **`analyse move`** (British spelling, matching
  `analyse_position` / `engine.analyse`). Canonical `board.fen()` for
  `fen_before`/`fen_after`. Status 200 (not 201) because nothing is created:
  decision-004 says moves use 201 "because each one adds a history record",
  and this route adds none.
- **decision-005 / game-store lesson**: the route does not touch `GameStore`,
  so there is no new store, cache or `conftest.py` reset.
- **decision-007**: `logging.getLogger(__name__)`, no `basicConfig`, no `print`.
- **decision-009**: pytest only; no lint gate.
- **decision-011**: reuse the alert vocabulary `own_piece_pinned` /
  `opponent_piece_pinned` (who is pinned, relative to the mover); reuse the
  503 "engine unavailable" mapping and the game-over shortcut (mate =
  `-MATE_SCORE`, other finished game = 0, no engine call on `fen_after`).
- **coding-standards**: docstrings, type hints, `_` private helpers,
  `UPPER_SNAKE_CASE` constants, messages name the operation, bad input and
  expectation, never log full request bodies.
- **testing-standards**: `TestClient`, one test file per module, no network,
  mocked boundaries, explicit expected values, parametrize repeats, assert
  status code + key phrase. No test may need `STOCKFISH_PATH`; no
  `@pytest.mark.engine` / `@pytest.mark.llm` tests in this slice.

### 1.3 Prior lessons that informed this spec

| Source | Lesson used |
|---|---|
| retrieval `tdd-orchestration-pitfalls.md` chunk 0 | `main.py` wiring is blocked for the implementer (new files only); red runs that die on one import error prove nothing per test. |
| retrieval `tdd-orchestration-pitfalls.md` chunk 2 | Put the wiring step in the plan up front as a human/coordinator step (section 9); structure API tests to fail on behavior, not imports (section 4.3); keep `red-proof.md` small with `sha256` hashes. |
| retrieval `domain-errors-and-422-strings.md` chunks 0, 1 | Router-only HTTP mapping, `"<operation> failed: "` prefix added once, `exc.args[0]`, 422 as a string without echoing values, explicit `0000` rejection (inherited from `apply_move`). |
| retrieval `game-store-no-await.md` chunk 2 | Slow async work (Stockfish) belongs in the handler/service, never inside `GameStore`; this slice does not use the store at all. |
| retrieval `uvicorn-app-logger.md` chunk 1 | New backend files use `logging.getLogger(__name__)` only. |
| storage `ffef88f5-8e17-4dcb-89d9-6bf811b59543` | Catch `TacticsError` specifically, never bare `ValueError`, so bugs become 500s; return a wrapped object (here, a payload object with an `tactical_alerts` list) rather than a bare list. |
| storage `b30da43d-e193-4c42-b726-9873dca3e6f8` | When the implementer prompt suggests wiring into existing files but the spec forbids it, follow the spec, create only new modules and report integration as a follow-up. |

Note: a `codebase_search` for `move_analysis` surfaced two lines of
`docs/holdout-task-set.md` (the task text and one success line). The planner
did not open that file; this spec was not derived from it.

## 2. Interfaces (exact)

### 2.1 `backend/app/services/move_analysis.py` (new). No FastAPI, no LLM

```python
OWN_PIECES_FORKED = "own_pieces_forked"
OPPONENT_PIECES_FORKED = "opponent_pieces_forked"
# Pin alert strings are exactly "own_piece_pinned" / "opponent_piece_pinned"
# (decision-011). The implementer may import OWN_PIECE_PINNED /
# OPPONENT_PIECE_PINNED from app.services.coach or redeclare them with the same values.

@dataclass(frozen=True)
class MoveAnalysis:
    """Per-move analysis payload (plan Phase 4): positions, move, metrics and tactical alerts."""
    move: str                         # canonical UCI (e1h1 -> e1g1)
    san: str
    fen_before: str                   # canonical board.fen() of the input
    fen_after: str                    # canonical board.fen() after the move
    delta_cp: int                     # >= 0, classify.eval_loss(best_cp, result_cp)
    bucket: str                       # "good" | "inaccuracy" | "mistake" | "blunder"
    tactical_alerts: tuple[str, ...]  # see 2.2, fixed order, no duplicates

async def analyse_move(fen: str, move: str, analyser: PositionAnalyser) -> MoveAnalysis:
    """Apply a UCI move, score it with the analyser, detect pins/forks and bundle the payload."""
```

`analyse_move` steps (the steps are the contract):
1. `result = moves.apply_move(fen, move)`. `MoveError` propagates unchanged.
   **The analyser is not called** if this raises.
2. `lines_before = await analyser(result.fen_before)`. If `[]`, raise
   `EngineUnavailableError("engine returned no analysis for FEN {fen!r}; expected at least one line")`.
   `best_cp = lines_before[0]["score_cp"]`.
3. `board_after = chess.Board(result.fen_after)`:
   - `is_checkmate()` → `result_cp = -MATE_SCORE` (from `app.services.engine`),
     analyser **not** called for `fen_after`;
   - else `is_game_over(claim_draw=False)` → `result_cp = 0`, analyser not called;
   - else `lines_after = await analyser(result.fen_after)`; `[]` raises
     `EngineUnavailableError` as in step 2; `result_cp = lines_after[0]["score_cp"]`.
4. `delta_cp = classify.eval_loss(best_cp, result_cp)`,
   `bucket = classify.bucket(delta_cp)`.
5. Alerts from `fen_after` (section 2.2).
6. Return `MoveAnalysis(...)`. `EngineUnavailableError` raised by the analyser
   propagates unchanged.

Steps 2-4 are behaviorally identical to `coach.build_move_context`. The
implementer **may** call `coach.build_move_context(result, analyser)` for
`delta_cp`, `bucket` and the pin alerts and add the fork alerts, or write the
logic in the new module; either is acceptable if the tests in section 5 pass
(see Q4 on dependency direction). `coach.py` must not be edited.

### 2.2 Tactical alerts

Computed on `fen_after`. The **mover** is the side to move in `fen_before`.
- `tactics.find_pins(fen_after)`: `own_piece_pinned` if any pin has
  `pinned_color == mover`; `opponent_piece_pinned` if any pin has the other color.
- `forks.find_forks(fen_after)`: `opponent_pieces_forked` if any fork has
  `forker_color == mover` (the mover's piece forks the opponent);
  `own_pieces_forked` if any fork has the other color (the mover's pieces are
  forked).
- Order is fixed: `own_piece_pinned`, `opponent_piece_pinned`,
  `own_pieces_forked`, `opponent_pieces_forked`. Each at most once. No
  tactics → empty.
- Alerts describe the whole position after the move, including motifs that
  already existed before it (Q3).
- `TacticsError` cannot occur for a canonical `fen_after` produced by
  `apply_move`; the router does not map it, and it must not catch bare
  `ValueError` (storage lesson `ffef88f5...`). If it ever occurs it is a 500.

### 2.3 `backend/app/api/analysis.py` (new). Router

```python
router = APIRouter(prefix="/api/analysis", tags=["analysis"])
AnalyserDep = Annotated[PositionAnalyser, Depends(get_position_analyser)]
_OPERATION = "analyse move"

class AnalyseMoveRequest(BaseModel):
    """Body of a per-move analysis request: the position and the UCI move played from it."""
    fen: str
    move: str

class MoveAnalysisOut(BaseModel):
    """Per-move analysis payload returned to the UI."""
    move: str
    san: str
    fen_before: str
    fen_after: str
    delta_cp: int
    bucket: str
    tactical_alerts: list[str]

@router.post("/move")   # 200
async def analyse_move_route(body: AnalyseMoveRequest, analyser: AnalyserDep) -> MoveAnalysisOut: ...
```

The response body has **exactly** these seven keys.

### 2.4 HTTP contract

| Case | Status | `detail` (always a `str`) key phrases |
|---|---|---|
| Legal move analysed | **200**, body = `MoveAnalysisOut` | n/a |
| Missing or mistyped `fen` / `move` | **422** (string via `main.validation_error_handler`) | `"invalid request"`, field name |
| Unparseable FEN or impossible position | **400** | `"analyse move failed"`, `"invalid FEN"` |
| Move not UCI (e.g. `Nf3`) | **400** | `"analyse move failed"`, `"not UCI"` |
| Illegal move, including `0000` | **400** | `"analyse move failed"`, `"illegal move"` |
| Engine unavailable or empty analysis | **503** | `"analyse move failed"`, `"engine unavailable"` / `"no analysis"` |

Check order: 422 → 400 → 503 → 200. Bad input never starts the engine.
`MoveError` → 400 and `EngineUnavailableError` → 503 with
`detail=f"analyse move failed: {exc.args[0]}"`. Unknown extra body fields
(e.g. `game_id`) are ignored (Pydantic default, as in decision-004).

Logging: one INFO line per success, e.g. `analysed move %s (bucket %s, %d
alerts)` with the canonical UCI move. Rejections at INFO naming the reason
(`bad input`, `engine unavailable`). Never log the request body.

## 3. Error behavior summary

- Service messages have no operation prefix; `MoveError` messages come
  unchanged from `apply_move`.
- Only `app/api/analysis.py` imports `fastapi`. Neither new module imports
  `openai` or any other LLM client, nor reads any env var (Stockfish config
  stays inside `position_analysis` / `engine`).

## 4. Mocking and test harness

### 4.1 Stockfish
A `FakeAnalyser` like the one in `backend/tests/test_coach_api.py`: an async
callable with canned lines per FEN, a `calls` list, and a switch that raises
`EngineUnavailableError`. It raises `AssertionError` on an unexpected FEN.
Canned lines are keyed by the **canonical** FENs (compute them with
`chess.Board(...).fen()` or from the response/`apply_move`).

### 4.2 LLM
Nothing to mock: no client exists. `test_analysis_modules_do_not_import_llm_client`
checks it (section 5.2).

### 4.3 Test app (router is not wired into `main.py`)
`test_analysis_api.py` must **not** rely on `app.main.app` for this route.
It builds its own app per test:
- `test_app = FastAPI()`;
- `test_app.add_exception_handler(RequestValidationError, validation_error_handler)`
  imported from `app.main` (importing it is allowed; `main.py` is not edited),
  so 422s have string details exactly as in production;
- import `app.api.analysis` **at call time**; tolerate `ModuleNotFoundError`
  only when `exc.name` is `app.api.analysis` or `app.services.move_analysis`
  (re-raise anything else), and in that case leave the router unmounted so
  every request gets 404 and each test fails on its status assertion, not on
  collection (lesson: tdd-orchestration-pitfalls chunk 2);
- `test_app.dependency_overrides[get_position_analyser] = lambda: fake`
  (`get_position_analyser` already exists, so it may be imported at module level);
- `TestClient(test_app)`.
No changes to `conftest.py`.

Service tests in `test_move_analysis.py` import `app.services.move_analysis`
at call time (helper `_service()`), as `test_position_analysis.py` does, and
use `@pytest.mark.anyio`.

### 4.4 Positions (derive FENs in tests with `chess.Board().push_uci(...)` or `apply_move`)
- `PIN_ON_OPPONENT`: from start, `d2d4 d7d5 c2c4 e7e6 b1c3`, then analyse
  `f8b4` (Black). Expected alerts `["opponent_piece_pinned"]`.
- `PIN_ON_OWN`: from start, `d2d4 e7e6 c2c4 f8b4`, then analyse `b1c3`
  (White). Expected `["own_piece_pinned"]`.
- `FORK_BY_MOVER`: `"r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1"`, move `d5c7`
  (SAN `Nc7+`). Knight forks king e8 + rook a8. Expected `["opponent_pieces_forked"]`.
- `FORK_AGAINST_MOVER`: `"4k3/8/8/8/2n5/8/1Q6/R3K3 w - - 0 1"`, move `a1a3`
  (SAN `Ra3`). Black knight c4 then attacks queen b2 + rook a3. Expected
  `["own_pieces_forked"]`.
- `FOOLS_MATE`: from start, `f2f3 e7e5 g2g4`, then analyse `d8h4` (checkmate).
- `STALEMATE`: `"k7/8/8/1Q6/8/8/8/K7 w - - 0 1"`, move `b5b6`.
- `CASTLING`: `"r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1"`, move `e1h1` →
  `move == "e1g1"`, `san == "O-O"`, alerts `[]`.
- `UNUSABLE_EP`: client FEN
  `"rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1"`, move `e7e5`;
  `fen_before == "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"`.
The tester should confirm each expected alert set with the existing
`find_pins` / `find_forks` while writing the tests; if any differs from the
above, stop and report rather than adjust silently.

## 5. Acceptance criteria (test names)

### 5.1 `backend/tests/test_move_analysis.py` (service, fake analyser, no HTTP)

- `test_analyse_move_returns_canonical_fens_move_and_san`. `e2e4` from start:
  `fen_before` = start FEN, `fen_after` = `"rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"`, `move == "e2e4"`, `san == "e4"`.
- `test_analyse_move_canonicalises_unusable_en_passant_square` (`UNUSABLE_EP`); the analyser is called with the canonical `fen_before`.
- `test_analyse_move_normalises_king_takes_rook_castling` (`CASTLING`).
- `test_analyse_move_computes_delta_and_bucket_from_both_positions`. Before
  `[{"score_cp": 50, "pv": ["d2d4"]}]`, after `[{"score_cp": 100, "pv": []}]` →
  `delta_cp == 150`, `bucket == "mistake"`.
- `test_analyse_move_bucket_boundaries`. Parametrized (best_cp, result_cp →
  delta, bucket): (0, 29 → 29, good), (0, 30 → 30, inaccuracy), (0, 99 → 99,
  inaccuracy), (0, 100 → 100, mistake), (0, 299 → 299, mistake), (0, 300 →
  300, blunder).
- `test_analyse_move_delta_never_negative`. Best 10, after -50 → `delta_cp == 0`, `good`.
- `test_analyse_move_calls_analyser_with_fen_before_then_fen_after`. `calls == [fen_before, fen_after]`.
- `test_checkmating_move_scores_mate_without_second_engine_call` (`FOOLS_MATE`,
  before 9999 → `delta_cp == 0`, `good`, exactly one call).
- `test_stalemating_move_scores_zero_without_second_engine_call` (`STALEMATE`,
  before 40 → `delta_cp == 40`, `inaccuracy`, exactly one call). Uses a
  non-zero before-score so 0 is distinguishable from `-MATE_SCORE` (closes
  the gap noted in decision-011).
- `test_analyse_move_reports_opponent_pin` (`PIN_ON_OPPONENT`).
- `test_analyse_move_reports_own_pin` (`PIN_ON_OWN`).
- `test_analyse_move_reports_fork_by_mover` (`FORK_BY_MOVER`).
- `test_analyse_move_reports_fork_against_mover` (`FORK_AGAINST_MOVER`).
- `test_analyse_move_without_tactics_has_no_alerts` (`e2e4` → `()`).
- `test_analyse_move_alert_order_is_fixed`. Construct or choose a position
  with a pin and a fork after the move (tester's choice, verified with the
  detectors) and assert the 2.2 order; if no simple position exists, the
  tester notes it and this criterion is dropped at review, not faked.
- `test_analyse_move_invalid_input_raises_move_error_without_engine_call`.
  Parametrized: `("not a fen", "e2e4")` (`"invalid FEN"`), start + `"Nf3"`
  (`"not UCI"`), start + `"e2e5"` (`"illegal move"`), start + `"0000"`
  (`"illegal move"`). `MoveError` raised; `calls == []`.
- `test_empty_analysis_raises_engine_unavailable`. Parametrized over before
  / after returning `[]`; message contains `"no analysis"`.
- `test_analyse_move_propagates_engine_unavailable`.
- `test_analyse_move_does_not_touch_game_store`. Store is empty before and after.
- `test_analysis_modules_do_not_import_llm_client`. Parse
  `app/services/move_analysis.py` and `app/api/analysis.py` with `ast`; no
  `import`/`from` of `openai` (also `anthropic`, `groq`, `litellm`).

### 5.2 `backend/tests/test_analysis_api.py` (own `FastAPI()` app, section 4.3)

Every error-path test asserts `isinstance(res.json()["detail"], str)` plus key phrases.

- `test_analyse_move_returns_200_with_exactly_payload_keys`. Keys ==
  `{move, san, fen_before, fen_after, delta_cp, bucket, tactical_alerts}`;
  `tactical_alerts` is a list.
- `test_analyse_move_returns_expected_payload_for_mistake`. `e2e4` from start,
  fake 50 / 100 → exact body
  `{"move": "e2e4", "san": "e4", "fen_before": <start>, "fen_after": <after e4>, "delta_cp": 150, "bucket": "mistake", "tactical_alerts": []}`.
- `test_analyse_move_returns_pin_and_fork_alerts`. Parametrized over
  `PIN_ON_OPPONENT`, `PIN_ON_OWN`, `FORK_BY_MOVER`, `FORK_AGAINST_MOVER` with
  their expected lists.
- `test_analyse_move_normalises_castling_over_http` (`CASTLING`).
- `test_analyse_move_checkmate_calls_engine_once` (`FOOLS_MATE`).
- `test_analyse_move_invalid_fen_returns_400`. `"analyse move failed"`, `"invalid FEN"`.
- `test_analyse_move_impossible_position_returns_400`. FEN `"8/8/8/8/8/8/8/8 w - - 0 1"`; `"invalid FEN"`.
- `test_analyse_move_non_uci_move_returns_400`. `"Nf3"`; `"not UCI"`.
- `test_analyse_move_illegal_move_returns_400`. Parametrized `"e2e5"`, `"0000"`; `"illegal move"`.
- `test_analyse_move_bad_input_does_not_call_engine`. Fake `calls == []` after a 400.
- `test_analyse_move_missing_field_returns_422_with_string_detail`. Parametrized over missing `fen` / `move`; `"invalid request"` and the field name.
- `test_analyse_move_mistyped_field_returns_422_with_string_detail`. `{"fen": 123, "move": "e2e4"}` → 422, `"fen"` in detail, and the submitted value is not echoed.
- `test_analyse_move_engine_unavailable_returns_503`. `"analyse move failed"`, `"engine unavailable"`.
- `test_analyse_move_empty_engine_analysis_returns_503`. Fake returns `[]`; `"no analysis"`.
- `test_analyse_move_does_not_create_or_change_games`. Game store still empty after a 200.

### 5.3 Reviewer-only checks (not tests)

- `move_analysis.py` does not import `fastapi` or `app.api`. No new module
  imports an LLM client or reads env vars.
- No tracked file is modified, in particular `backend/app/main.py`,
  `backend/app/api/games.py`, `backend/app/services/coach.py`,
  `backend/tests/conftest.py`.
- Router catches `MoveError` and `EngineUnavailableError` only (no bare
  `ValueError` / `Exception`), builds details from `exc.args[0]`.
- Docstrings, type hints, module logger, no `print`, no request body in logs.

## 6. Files

Create (implementer):
- `backend/app/services/move_analysis.py`
- `backend/app/api/analysis.py`

Create (tester):
- `backend/tests/test_move_analysis.py`
- `backend/tests/test_analysis_api.py`

Do not touch: `backend/app/main.py`, `backend/app/api/games.py`,
`routes.py`, `coach.py` (api and service), `moves.py`, `engine.py`,
`position_analysis.py`, `classify.py`, `tactics.py`, `forks.py`,
`skewers.py`, `game_store.py`, `conftest.py`, `pyproject.toml` (no new
dependencies), `ai_chess_coach_project_plan.md` (Phase 4 boxes stay
unticked: partial slice), `.memory/`, `.claude/`.

## 7. Notes for the tester

- Write expected strings and payloads literally; do not import constants from
  the implementation.
- Red is expected as: API tests → 404 Not Found (router unmounted); service
  tests → per-test `ModuleNotFoundError` from `_service()`.
- Keep `red-proof.md` small: record `sha256` per test file rather than
  pasting full output (tdd-orchestration-pitfalls chunk 2).

## 8. Out of scope

- **Router wiring in `backend/app/main.py`** (follow-up, section 9). Until it
  lands, `POST /api/analysis/move` is not reachable from the real app.
- Changing `POST /api/games/{game_id}/moves` (`games.py`) to return or record
  the analysis (Q1).
- Evaluation cache and "one engine call per move" (plan Phase 2 lines 39-40);
  this slice makes up to two analyser calls per request.
- File control / open files, skewers, discovered attacks, relative pins as alerts.
- `best_line`, `best_move`, raw `best_cp`/`result_cp` in the response (Q2).
- Any LLM work (Phase 5), frontend badge (Phase 6), the OpenAPI 422 schema gap
  noted in decision-004, memory entries.

## 9. Follow-up: router wiring (for the human or main session after green)

Two lines in `backend/app/main.py`, nothing else:
- `from app.api.analysis import router as analysis_router` next to the other router imports;
- `app.include_router(analysis_router)` after `app.include_router(coach_router)`.
Optionally then add one smoke test against `app.main.app`. The implementer
must not make this edit (storage lesson `b30da43d...`).

## 10. Open questions for the human (H1)

- **Q1: separate endpoint vs. the move endpoint.** The plan's per-move path
  says the analysed move is recorded in the session store and the payload is
  returned "after every move". This slice is a separate stateless
  `POST /api/analysis/move {fen, move}` because `games.py` may not be edited.
  Confirm, and say whether a later slice should fold it into
  `POST /api/games/{id}/moves` (which would also let Phase 5 reuse stored
  evaluations).
- **Q2: payload fields.** Spec returns `move, san, fen_before, fen_after,
  delta_cp, bucket, tactical_alerts`. Should it also return `best_line` /
  `best_move` (needed by the Phase 5 context) or the raw scores?
- **Q3: alerts for motifs that existed before the move.** Alerts describe the
  whole position after the move (as decision-011 does for pins). Alternative:
  report only motifs newly created by the move. Confirm.
- **Q4: fork alert names and dependency direction.** New names
  `own_pieces_forked` / `opponent_pieces_forked` mirror decision-011's pin
  names. Accept? Also: reusing `coach.build_move_context` makes the Phase 4
  service depend on the Phase 5 module; a later refactor could invert it
  (coach depends on move_analysis). OK for now?
- **Q5: operation name.** `"analyse move failed: ..."` (British, matching the
  codebase) vs `"analyze move"`. Confirm.
