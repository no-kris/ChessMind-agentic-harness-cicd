# Iteration Log: backend-test-author

## Run 2026-11-11: app/services/engine.py

**Baseline** (branch `docs/memory-audit-run-001`, HEAD `7f9d135`)

`git status --short` at run start: empty (clean working tree).

STOCKFISH_PATH was set (`/usr/games/stockfish`). Baseline suite: 76 passed, 0 skipped, 0 failed.

Baseline coverage (`uv run pytest --cov=app --cov-report=term-missing`):

| Module | Stmts | Miss | Cover |
|---|---|---|---|
| app/api/games.py | 70 | 0 | 100% |
| app/api/routes.py | 5 | 0 | 100% |
| app/main.py | 34 | 0 | 100% |
| app/services/classify.py | 10 | 0 | 100% |
| app/services/engine.py | 18 | 1 | 94% (line 17) |
| app/services/game_store.py | 57 | 0 | 100% |
| app/services/moves.py | 32 | 0 | 100% |
| TOTAL | 226 | 1 | 99% |

**Target:** `app/services/engine.py`. It is the only module below 100%. Before this run, its only tests were the two `@pytest.mark.engine` integration tests. The missing-path error (line 17), the depth cap, the side-to-move score flip and the analysis lock had no direct test.

**Added:** `backend/tests/test_engine_unit.py` (20 test cases, no engine marker). They mock the boundary (`chess.engine.popen_uci` and a fake engine object), so they run without Stockfish.

**After:** 96 passed, 0 skipped. `ruff check .`: all checks passed. Coverage: engine.py 94% -> 100%, total 99% -> 100%.

**Spot-check:** a pytest plugin in the session scratchpad (outside the repo) replaced functions in `app.services.engine` in memory only. `app/` was never edited.

| Mutant | Failing new tests |
|---|---|
| `open_engine` without the STOCKFISH_PATH guard | 2 |
| `analyse` without `min(depth, MAX_DEPTH)` | 2 |
| `analyse` scoring from White's view instead of side to move | 2 |
| `analyse` without `_analysis_lock` | 1 |

**Findings (not fixed; reported):**
- `tests/test_engine.py`: the `@pytest.mark.engine` tests are not skipped when STOCKFISH_PATH is unset. Nothing in conftest or pyproject skips them, so they would fail with RuntimeError. This conflicts with the testing standard "Tests must pass without optional env vars unless they carry one of those marks" only if marked tests are expected to auto-skip. Proposed: a conftest hook that skips `engine` tests when STOCKFISH_PATH is unset. Left to a human because it changes an existing test file.
- `app/services/engine.py` has no module docstring and no logger. Its `RuntimeError` message names the variable but not what was expected. Coding standards ask for that. This was not changed because the file is production code.
- The new file is `test_engine_unit.py`, not an edit to `test_engine.py`. This breaks the "one test file per module" standard because existing test files may not be edited.

**Final `git status --short`:** 
- ?? backend/tests/test_engine_unit.py
- ?? docs/iteration-log-test-author.md

## Run 2026-11-17: orchestrator red stage, pin-detection-2026-11-17

**Baseline** (branch `main`, HEAD `c760f59`). `git status --short` at stage start (exit 0):

```
 M backend/app/main.py
?? docs/orchestrator-runs/
```

`main.py` change is pre-existing and human-owned (line endings); not touched. Baseline suite (`uv run pytest` via test_runner): 96 passed, exit 0. The two `test_engine.py` tests ran and passed (not skipped).

**Added:** `backend/tests/test_tactics.py`. It has 11 test functions and 27 cases, covering spec v3 sections 5.1 to 5.8 with the spec's names, ids and expected values. The 5.7 test name was kept as accepted at H1 #3.

**Red run:** exit 2, `ModuleNotFoundError: No module named 'app.services.tactics'` at collection, "Interrupted: 1 error during collection". This is the reason spec section 7 expects. Evidence and the full file copy are in `docs/orchestrator-runs/pin-detection-2026-11-17/red-proof.md`.

**Observation (not changed):** a module-level import error interrupts the whole pytest session. So the red run collects the other 96 tests but does not run them, and their status rests on the baseline run. The rubric's "not an import error" wording targets test-side typos. Here the spec names a missing production module as the expected red reason.

**Files written:** `backend/tests/test_tactics.py` (new), `docs/orchestrator-runs/pin-detection-2026-11-17/red-proof.md` (new), this log entry. No refused tool calls.

## Run 2026-11-17/18: orchestrator red stage, coach-explain-2026-11-17

**Baseline** (branch `feat/pin-detection`, HEAD `8fb58d1`). `git status --short` at stage start (exit 0):

```
?? docs/orchestrator-runs/coach-explain-2026-11-17/
```

Baseline suite (test_runner, `uv run pytest`): 123 passed, exit 0. The two `test_engine.py` tests ran and passed, so STOCKFISH_PATH is set. `backend/app/main.py` was left unchanged, per the human's constraint.

**Added:** `backend/tests/test_coach.py` (77 cases), `backend/tests/test_position_analysis.py` (7), `backend/tests/test_coach_api.py` (16). They cover every test name in spec sections 5.1 to 5.3. None needs Stockfish, and none carries the engine or llm mark.

**Design choice:** the new production modules are imported at call time (`importlib.import_module`), not at module level. The previous run showed that one module-level ModuleNotFoundError interrupts the whole session. That would hide the API tests' 404 failures and the existing suite's result. With lazy imports, the red run collects and runs everything. The `test_coach_api.py` autouse fixture installs the dependency override only once `app.services.position_analysis` exists, and it tolerates only that exact missing module.

**Red run:** exit 1, 100 failed, 123 passed. The service tests fail with `ModuleNotFoundError` for `app.services.coach` and `app.services.position_analysis`. The API tests fail on `assert 404 == ...` or on `'explain move failed' in 'Not Found'`. Evidence and full file copies are in `docs/orchestrator-runs/coach-explain-2026-11-17/red-proof.md`.

**Spec deviations reported (not hidden):**
- Spec section 4 writes the override as `= fake`. The tests use `= lambda: fake` because FastAPI calls the override to get the value.
- The OSError test uses a realistic FileNotFoundError that carries the path. It asserts that the path is absent from the message (spec 2.1), so the implementer cannot use `str(exc)` as `{reason}`.

**Files written:** the three test files above (new), `red-proof.md` (new), this log entry. No refused tool calls.

## Run 2026-11-23: orchestrator red stage, fork-detection-2026-11-23

**Baseline** (branch `main`). `git status --short` at stage start (exit 0): 42 tracked files modified, plus untracked `.memory/storage.db` and `docs/orchestrator-runs/fork-detection-2026-11-23/`. That is three more modified files than the 39 in the run's `log.md` (`.claude/agents/backend-tester.md`, `mcp/roles.allowlist.json`, `mcp/tools_server.py`, consistent with the H1 `file_sha256` grant). All were pre-existing and none was touched. Baseline suite (test_runner, `uv run pytest`): 223 passed, exit 0. The engine tests ran, so STOCKFISH_PATH is set.

**Position confirmation:** spec section 5 forbids frozen confirmation assertions in `test_forks.py`, so I wrote a separate scratch file `backend/tests/test_forks_spec_positions.py` (29 cases, python-chess only). It checks every spec FEN for validity and exact geometric forks, the two 5.4 preconditions, and the 5.8 error inputs. All passed (252 passed, exit 0), including the three [verify] positions. No expected value was changed. To run it after `test_forks.py` existed, I briefly replaced `test_forks.py` with a placeholder and then restored it. The hash is identical before and after (`6acead...`).

**Added:** `backend/tests/test_forks.py` (15 functions, 32 cases, spec 5.1 to 5.9 names, ids and values) and the scratch file above.

**Red run:** exit 2. `ModuleNotFoundError: No module named 'app.services.forks'` at collection, then "Interrupted: 1 error during collection". This proves only that the module is missing, not each assertion. The details, both full file copies and the sha256 values are in `docs/orchestrator-runs/fork-detection-2026-11-23/red-proof.md`.

**Observation:** the scratch file adds a second new test file beyond spec section 6, and it departs from "one test file per module". It is listed in `red-proof.md` so that G2 counts it, and it must stay green.

**Files written:** `backend/tests/test_forks.py` (new), `backend/tests/test_forks_spec_positions.py` (new), `red-proof.md` (new), this log entry. No refused tool calls.

## Run 2026-11-23: orchestrator green stage, fork-detection-2026-11-23, round 1

**Integrity (checked before running tests):** I read `test_forks.py` and `test_forks_spec_positions.py` and both are identical to the copies quoted in `red-proof.md`. Their `file_sha256` values match the red-proof values (`6acead27...` and `4274e47b...`). `git_status` shows no new file under `backend/tests/` beyond the two listed in `red-proof.md`, and no `frontend/` changes, so no `npm run build` was run. The other new untracked entries since Stage 3 are `backend/app/services/forks.py` (implementer) and `.memory/storage-audit.log` (not created by the tester; reported for attribution).

**Green run:** `uv run pytest` (test_runner, path `backend`): exit 0, 284 collected, 284 passed, 1 warning (the pre-existing starlette deprecation). That matches the expected 223 + 29 + 32. Full verbatim output is in `docs/orchestrator-runs/fork-detection-2026-11-23/green-report-round-1.md`.

**Not proven:** whether each assertion would catch a wrong implementation (same caveat as the red stage). Coverage was not measured.

**Files written:** `green-report-round-1.md` (new), this log entry. No test or production file was touched. No refused tool calls.

## Run 2026-11-30: standalone, app/services/forks.py edge cases

**Target:** named by the caller: `backend/app/services/forks.py`, two open review gaps. (1) One enemy piece is targeted by two distinct forks at once. (2) Invalid input raises exactly `TacticsError`, not a subclass. Also bare-king, 7th/2nd-rank pawn and a/h-file edge-pawn positions.

**Baseline** (branch `feat/discovered-attack-detector`, HEAD `3dba921`). `git status --short` at run start (exit 0):

```
?? .eval-artifacts/runs/holdout-ho-05-2026-11-30.baseline.txt
```

That untracked file existed before this run, and I did not touch it. The engine tests ran and passed rather than being skipped, which shows STOCKFISH_PATH is set.

**Before (verbatim test_runner output, `uv run pytest`, path `backend`).** ANSI colour escape codes are removed for readability. No other change.

```
Project: backend (python)
== uv run pytest (exit 0) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 312 items

tests/test_api.py .......                                                [  2%]
tests/test_classify.py ..........                                        [  5%]
tests/test_classify_positions.py .............                           [  9%]
tests/test_coach.py .................................................... [ 26%]
.........................                                                [ 34%]
tests/test_coach_api.py ................                                 [ 39%]
tests/test_engine.py ..                                                  [ 40%]
tests/test_engine_unit.py ....................                           [ 46%]
tests/test_forks.py ................................                     [ 56%]
tests/test_forks_spec_positions.py .............................         [ 66%]
tests/test_game_store.py .............                                   [ 70%]
tests/test_games_api.py ....................                             [ 76%]
tests/test_moves.py ...........                                          [ 80%]
tests/test_position_analysis.py .......                                  [ 82%]
tests/test_skewers.py ...........................                        [ 91%]
tests/test_tactics.py ...........................                        [100%]

=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 312 passed, 1 warning in 6.61s ========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpdshlzu` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: PASS (uv run pytest exit code 0)
```

**Added:** `backend/tests/test_forks_edge_cases.py`. It has 5 parametrized test functions and 19 cases. I derived every expected value by hand from board geometry, then checked each FEN for validity: the side not to move is never in check, and there are no extra attacks.
- `test_one_target_attacked_by_two_forkers_appears_in_both_forks` (2 cases). In the first, knights c3 and f4 both fork the queen on d5. In the second, rook d1 and pawn e4 share the knight on d5 and also cross piece types. Each case asserts the full list, so the shared square must appear in both forks.
- `test_pawn_on_seventh_or_second_rank_forks_the_squares_ahead` (4 cases): a white pawn on e7 and a black pawn on d2 forking onto the back rank, and home-rank pawns on e2 and e7.
- `test_edge_file_pawn_attacks_do_not_wrap_to_the_other_side` (4 cases): white and black a- and h-pawns. Each position puts an enemy piece on the square that a wrap-around bug would reach, so a wrap bug would report a fork.
- `test_bare_king_alone_is_one_target_so_no_fork` (2 cases): a lone king in check from a knight or a queen gives `[]`.
- `test_invalid_fen_raises_exactly_tactics_error` (7 cases: garbage, empty, no kings, only a bare black king, opposite side in check, white pawn on the 8th rank, black pawn on the 1st rank). Each case asserts `type(exc) is TacticsError` and the key phrase "invalid FEN".

**After (verbatim test_runner output, `uv run pytest`, path `backend`).** ANSI colour escape codes are removed. No other change.

```
Project: backend (python)
== uv run pytest (exit 0) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 331 items

tests/test_api.py .......                                                [  2%]
tests/test_classify.py ..........                                        [  5%]
tests/test_classify_positions.py .............                           [  9%]
tests/test_coach.py .................................................... [ 24%]
.........................                                                [ 32%]
tests/test_coach_api.py ................                                 [ 37%]
tests/test_engine.py ..                                                  [ 37%]
tests/test_engine_unit.py ....................                           [ 43%]
tests/test_forks.py ................................                     [ 53%]
tests/test_forks_edge_cases.py ...................                       [ 59%]
tests/test_forks_spec_positions.py .............................         [ 67%]
tests/test_game_store.py .............                                   [ 71%]
tests/test_games_api.py ....................                             [ 77%]
tests/test_moves.py ...........                                          [ 81%]
tests/test_position_analysis.py .......                                  [ 83%]
tests/test_skewers.py ...........................                        [ 91%]
tests/test_tactics.py ...........................                        [100%]

=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 331 passed, 1 warning in 7.04s ========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpdshlzu` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: PASS (uv run pytest exit code 0)
```

331 = 312 + 19, so all new cases ran and passed. No existing test changed status.

**Coverage:** pending, both before and after. `test_runner` runs without `--cov`, and this session had no real shell. `forks.py` was already fully exercised by `test_forks.py` and `test_forks_spec_positions.py`, so these tests close behavioural review gaps rather than line-coverage gaps. Lint was not run (`test_runner` does not run ruff).

**Not proven:** that each new assertion would fail against a wrong implementation. No mutation spot-check was run. The edge-pawn and shared-target positions are built so that the specific bugs named above would change the result.

**Observations (not changed):**
- The new file adds a third test file for `forks.py`. This departs from "one test file per module", because existing test files may not be edited (same reason as earlier runs). Proposed: a human merges `test_forks_edge_cases.py` into `test_forks.py`.
- `TacticsError` subclasses `ValueError`, and `forks.py` re-imports it from `tactics.py`. The exact-class test pins that contract, so a future `ForksError(TacticsError)` would fail it on purpose.

**Final `git status --short`** (before this log entry was written):

```
?? .eval-artifacts/runs/holdout-ho-05-2026-11-30.baseline.txt
?? backend/tests/test_forks_edge_cases.py
```

**Files written:** `backend/tests/test_forks_edge_cases.py` (new), this log entry. No production or existing test file was touched. No refused tool calls.
