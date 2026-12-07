# Review: holdout-ho-03-2026-11-30, round 1

Verdict: **pass**

Inputs read: `spec.md` (revision 1, approved at H1, Q1-Q5 take the spec defaults), `red-proof.md`, `green-report-round-1.md`, `implementer-log.md`, `backend/tests/test_move_analysis.py`, `backend/tests/test_analysis_api.py`, `backend/app/services/move_analysis.py`, `backend/app/api/analysis.py`. For context I also read the unchanged `moves.py`, `coach.py`, `position_analysis.py`, `classify.py`, `game_store.py` and `main.py`, and ran `git_status`.

## Retrieved lessons used (proj-lessons, ceiling internal)

| Source | Chunk | Used for |
|---|---|---|
| `domain-errors-and-422-strings.md` | 0, 1 | Error-contract check: only the router maps errors to HTTP, the prefix is added once, `exc.args[0]` is used, 422 is a string that does not echo input, and `0000` is rejected |
| `tdd-orchestration-pitfalls.md` | 0, 1, 2 | `main.py` is not edited (wiring is a follow-up), the API red run failed on behaviour (404) rather than on an import, and `red-proof.md` records sha256 hashes |
| `game-store-no-await.md` | 1, 2 | Statelessness: the new code does not use `GameStore` at all |
| `uvicorn-app-logger.md` | 0, 1 | `logging.getLogger(__name__)` is used, with no `basicConfig` and no `print` |

## Code vs. spec

| Spec item | Verified how |
|---|---|
| 2.1 constants and `MoveAnalysis` frozen dataclass with 7 fields, alerts a `tuple[str, ...]` | `move_analysis.py:20-36`. The pin names are redeclared with the decision-011 values, which the spec allows (Q4 option). |
| 2.1 step 1: `apply_move` runs first, `MoveError` propagates, the analyser is not called | `move_analysis.py:80` is the first statement and has no `try`. |
| Step 2: `fen_before` analysed; `[]` raises `EngineUnavailableError` with the exact spec message | `move_analysis.py:39-44`, `:81`. The message text matches 2.1 character for character. |
| Step 3: checkmate gives `-MATE_SCORE`, other game over (`claim_draw=False`) gives 0, and neither calls the engine. Otherwise `fen_after` is analysed | `move_analysis.py:47-54`, `:82` |
| Step 4: `classify.eval_loss` / `classify.bucket` reused, not re-implemented | `move_analysis.py:83`, `:90` |
| 2.2 alerts: mover = side to move in `fen_before`; pins keyed on `pinned_color`, forks on `forker_color` (own = forker is not the mover); fixed order; no duplicates | `move_analysis.py:57-71`. Built from colour sets, so each alert appears at most once. The order matches 2.2. I checked the field names against `tactics.py:26` and `forks.py:21`. |
| 2.2 `TacticsError` / bare `ValueError` not caught | `move_analysis.py` has no `try`. The router catches only `MoveError` (a `ValueError` subclass, caught by name) and `EngineUnavailableError` (`analysis.py:55`, `:58`). |
| 2.3 router prefix/tags, `AnalyserDep`, `_OPERATION = "analyse move"`, request/response models, `POST /move` with default 200 | `analysis.py:15-38`, `:46-47` |
| 2.3 exactly seven response keys, alerts as a list | `analysis.py:67-75` |
| 2.4 `MoveError` gives 400 and `EngineUnavailableError` gives 503, detail `f"analyse move failed: {exc.args[0]}"` | `analysis.py:41-43`, `:55-60` (lesson domain-errors chunk 1) |
| 2.4 check order 422 → 400 → 503 → 200; bad input never starts the engine | Pydantic validates before the handler runs. `apply_move` runs before any analyser call. |
| 2.4 logging: one INFO line on success with the canonical move, INFO on rejection naming the reason, request body never logged | `analysis.py:56`, `:59`, `:61-66`. Only the move, bucket and alert count are logged (lesson uvicorn-app-logger chunk 1). |
| 3 / 5.3: only `analysis.py` imports `fastapi`; `move_analysis.py` imports neither `fastapi` nor `app.api`; no LLM client; no env var reads | I read the imports: `move_analysis.py:7-14`, `analysis.py:3-11`. A `codebase_search` for `os.getenv` under `backend/app` finds only `main.py`. |
| Zero-LLM requirement | No LLM import or call in either module. This is also checked by the AST test. |
| Statelessness (decision-005, lesson game-store-no-await chunk 2) | Neither module imports `game_store`, and there is no `StoreDep`. |
| 5.3 / 6: no tracked file modified | `git_status` shows only untracked entries (`??`), all of them new files from this run plus the pre-existing baseline file. `main.py`, `games.py`, `coach.py` and `conftest.py` are unchanged (lesson tdd-orchestration-pitfalls chunk 0/2). |
| 5.3 docstrings, type hints, module logger, no `print` | Every module, class and function has a docstring and type hints. Both modules define `logger = logging.getLogger(__name__)`. There is no `print`. |
| 8 out of scope: nothing extra was built | No `best_line`/`best_move`/raw scores in the payload, no cache, no `main.py` wiring, and no skewer, discovered-attack or file-control alerts. |

## Tests vs. spec

Every acceptance criterion in 5.1 and 5.2 has a test with that name. I checked that the assertions are real:

- **Checkmate and stalemate tests have teeth.** `eval_loss(b, r) = max(0, b + r)` and `MATE_SCORE = 10000`. In the checkmate test, `9999 + (-10000)` clamps to 0 (`good`); taking the wrong branch would give 9999 (`blunder`). In the stalemate test, `40 + 0 = 40` (`inaccuracy`); the mate branch would give 0. Both also assert `calls == [fen]`, and the fake raises on any unexpected FEN. (`test_move_analysis.py`, both tests near `FOOLS_MATE` / `STALEMATE`)
- **Exact values.** The payload test compares the whole body exactly. Bucket boundaries cover all six spec edges. Alert tests compare whole tuples (service) or lists (API).
- **Alert order.** This criterion is kept, not dropped. The tester's `ALL_FOUR_ALERTS` position makes all four alerts fire at once. The precondition test confirms with the existing detectors that both colours pin and both colours fork. I also checked the position by hand: it is legal, White is not in check before the move, and Nc7+ is check but not mate.
- **Error paths are covered.** There are four service `MoveError` cases, each asserting `calls == []`. Empty analysis is tested for both the before and after positions, and engine unavailability is propagated. At the API level there are 400 tests (invalid FEN, impossible position, not UCI, illegal and `0000`), a no-engine-on-bad-input test, 422 missing and mistyped field tests, and 503 tests for an unavailable engine and an empty analysis. Every error test asserts `isinstance(detail, str)` plus the key phrases.
- **4.3 harness.** Each test builds its own `FastAPI()` app with `main.validation_error_handler` and imports the router at call time. Only the two module names are tolerated as `ModuleNotFoundError`; anything else is re-raised. The dependency override returns the fake, and `conftest.py` is unchanged. The red run shows every API test failing on `404 == <expected>`, not at collection (lesson tdd-orchestration-pitfalls chunk 2).
- **Freeze.** The sha256 hashes in the green report match `red-proof.md`, and the test files I read match the section 7 copies.

### Tester's listed deviations

| Deviation | Judgement |
|---|---|
| 422 missing-field test asserts `body.<field>` instead of the bare field name | Accepted, and stronger than the spec. A bare `"move"` check would always pass because the route path `/api/analysis/move` contains the word. The handler in `main.py` renders locations as `body.fen` / `body.move`. |
| Store tests patch `create/get/append_move/pop_move/delete` with recorders instead of checking that the store is empty before and after | Accepted. This also catches reads (`get`), which an emptiness check would miss. One small gap: a direct write to the private `_games` dict would not be caught. The code does not import the store at all, which I checked under 5.3, so this does not affect the verdict. |
| Extra test `test_spec_positions_match_existing_detectors` (7 cases) | Accepted. It is the empirical form of the 4.4 instruction to confirm the positions against the detectors, and it only uses existing modules. |
| `red-proof.md` contains the full test text despite spec section 7 ("keep it small") | Process deviation only, and the sha256 hashes are present as the lesson asks. The tester read it back during green, so the size problem described in tdd-orchestration-pitfalls chunk 0 did not happen. No effect on code or tests. |
| Service alert tests compare tuples | Correct, because spec 2.1 types the field as `tuple[str, ...]`. |

## Non-blocking observations (no action required for this run)

- `move_analysis.py:16` defines `logger` but never uses it. 5.3 asks only for a module logger, so this is harmless.
- `spec.md` still says "Status: awaiting H1 approval (revision 1)" in its header. The orchestrator handoff says it was approved at H1. The header was not updated.
- Follow-up from spec section 9 is still open: wire the router into `backend/app/main.py` (two lines, human or main session). Until then, `POST /api/analysis/move` cannot be reached from the real app.

## Findings

None.
