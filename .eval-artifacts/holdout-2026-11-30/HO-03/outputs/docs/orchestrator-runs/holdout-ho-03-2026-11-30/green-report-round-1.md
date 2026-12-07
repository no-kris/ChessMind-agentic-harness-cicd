# Green report: holdout-ho-03-2026-11-30, round 1 (Stage 6, tester)

Spec: `docs/orchestrator-runs/holdout-ho-03-2026-11-30/spec.md` (revision 1).
Red proof: `docs/orchestrator-runs/holdout-ho-03-2026-11-30/red-proof.md` (not modified).
Implementer handoff: `docs/orchestrator-runs/holdout-ho-03-2026-11-30/implementer-log.md` (round 1).
Date: 2026-11-30.

## Result

**GREEN.** `uv run pytest` (via `test_runner`, `path: backend`, `install: false`) exited **0**: 369 passed, 0 failed, 0 skipped, 1 warning. 369 = 312 baseline + 57 new test cases from `red-proof.md`, which means all 50 cases that were red now pass. No frontend files changed, so `npm run build` was not required (see section 4). Lint is not part of this run and is not reported as a pass or a fail.

## 1. Backend suite output (verbatim `test_runner` output, exit code 0)

ANSI colour escape sequences are removed for readability. Nothing else was changed.

```
Project: backend (python)
== uv run pytest (exit 0) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 369 items

tests/test_analysis_api.py ....................                          [  5%]
tests/test_api.py .......                                                [  7%]
tests/test_classify.py ..........                                        [ 10%]
tests/test_classify_positions.py .............                           [ 13%]
tests/test_coach.py .................................................... [ 27%]
.........................                                                [ 34%]
tests/test_coach_api.py ................                                 [ 38%]
tests/test_engine.py ..                                                  [ 39%]
tests/test_engine_unit.py ....................                           [ 44%]
tests/test_forks.py ................................                     [ 53%]
tests/test_forks_spec_positions.py .............................         [ 61%]
tests/test_game_store.py .............                                   [ 64%]
tests/test_games_api.py ....................                             [ 70%]
tests/test_move_analysis.py .....................................        [ 80%]
tests/test_moves.py ...........                                          [ 83%]
tests/test_position_analysis.py .......                                  [ 85%]
tests/test_skewers.py ............................                       [ 92%]
tests/test_tactics.py ...........................                        [100%]

=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 369 passed, 1 warning in 7.55s ========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpPjzi87` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: PASS (uv run pytest exit code 0)
```

Notes:
- `tests/test_move_analysis.py` has 37 cases (30 that were red + 7 precondition cases). `tests/test_analysis_api.py` has 20 cases (all were red). All 57 pass.
- `tests/test_engine.py` (2 tests) ran and passed, as at baseline. They were not skipped. I did not look for or set up Stockfish.
- The `VIRTUAL_ENV` line is a uv notice and the `DeprecationWarning` comes from starlette. Both were already present before this run, and neither is a test failure.

## 2. Test files compared with `red-proof.md`

Before running the suite I read each test file listed in `red-proof.md` with `file_read`, compared it with the copy quoted in `red-proof.md` section 7, and hashed it with `file_sha256`.

| File | sha256 in `red-proof.md` (section 5) | sha256 now | Content compared with the section 7 copy | Status |
|---|---|---|---|---|
| `backend/tests/test_move_analysis.py` | `94d8bfc9f8d49a3c3c1ed30a4de0aa9633a1c93ee274486074864503d01a2760` | `94d8bfc9f8d49a3c3c1ed30a4de0aa9633a1c93ee274486074864503d01a2760` | no differing lines | **identical to `red-proof.md`** |
| `backend/tests/test_analysis_api.py` | `50cece26a24c0d3264c464545fd38d58f2f04e99d6fb0851817b2bcf83503f73` | `50cece26a24c0d3264c464545fd38d58f2f04e99d6fb0851817b2bcf83503f73` | no differing lines | **identical to `red-proof.md`** |

## 3. New files under `backend/tests/` not listed in `red-proof.md`

`git_status` (exit 0) at the start of this stage:

```
== git status --short (exit 0) ==
?? .eval-artifacts/runs/holdout-ho-03-2026-11-30.baseline.txt
?? backend/app/api/analysis.py
?? backend/app/services/move_analysis.py
?? backend/tests/test_analysis_api.py
?? backend/tests/test_move_analysis.py
?? docs/orchestrator-runs/holdout-ho-03-2026-11-30/
```

- The only untracked files under `backend/tests/` are `test_analysis_api.py` and `test_move_analysis.py`. Both are listed in `red-proof.md`. **There are no other new test files.**
- No tracked file appears as modified (no ` M` lines). This includes `backend/tests/conftest.py` and `backend/app/main.py`.
- Compared with the `git_status` recorded after red in `red-proof.md`, there are exactly two new entries: `backend/app/api/analysis.py` and `backend/app/services/move_analysis.py`. These match the two production files named in the implementer log.

## 4. Frontend

`git_status` lists no path under `frontend/`, so no frontend files changed. As the role rules say, `npm run build` (`test_runner`, `path: frontend`, `suite: build`) was therefore **not run** and is not required for this round.

## 5. Refused tool calls

None.
