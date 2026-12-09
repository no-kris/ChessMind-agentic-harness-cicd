# Green report, round 1: holdout-ho-02-2026-11-30

Author role: tester (Stage 6, green re-run)
Date: 2026-11-30
Inputs: `spec.md` (revision 1), `red-proof.md` (frozen, not modified),
`implementer-log.md` (round 1), `backend/app/services/file_control.py` (new, untracked).

No test file or production file was edited in this stage. This report is the only file written.

## Verdict

**GREEN.** `uv run pytest` exit code **0**. 354 collected, 354 passed, 0 failed, 0 errors,
0 skipped, 1 warning (pre-existing starlette deprecation, also present at baseline and in the
red run). That matches the expected 354 (312 baseline + 42 new).
The test file is byte-identical to the red-proof copy (sha256 match).
No frontend files changed, so `npm run build` was not required and was not run.

## 1. Test run: verbatim output

Tool: `test_runner` (coursetools_tester), `path: "backend"`, `install: false` -> `uv run pytest`.
**Exit code: 0.**

The only change from the tool output is that ANSI colour escape sequences were removed. Nothing
else was edited or trimmed. Line padding is kept as in the tool output.

```
Project: backend (python)
== uv run pytest (exit 0) ==
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.1.1, pluggy-1.6.0
rootdir: /workspace/backend
configfile: pyproject.toml
testpaths: tests
plugins: cov-7.1.0, anyio-4.15.1
collected 354 items

tests/test_api.py .......                                                [  1%]
tests/test_classify.py ..........                                        [  4%]
tests/test_classify_positions.py .............                           [  8%]
tests/test_coach.py .................................................... [ 23%]
.........................                                                [ 30%]
tests/test_coach_api.py ................                                 [ 34%]
tests/test_engine.py ..                                                  [ 35%]
tests/test_engine_unit.py ....................                           [ 40%]
tests/test_file_control.py ..........................................    [ 52%]
tests/test_forks.py ................................                     [ 61%]
tests/test_forks_spec_positions.py .............................         [ 70%]
tests/test_game_store.py .............                                   [ 73%]
tests/test_games_api.py ....................                             [ 79%]
tests/test_moves.py ...........                                          [ 82%]
tests/test_position_analysis.py .......                                  [ 84%]
tests/test_skewers.py ............................                       [ 92%]
tests/test_tactics.py ...........................                        [100%]

=============================== warnings summary ===============================
../../opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53
  /opt/venv/lib/python3.13/site-packages/starlette/testclient.py:53: DeprecationWarning: The anyio.abc.BlockingPortal alias is deprecated, use anyio.from_thread.BlockingPortal instead.
    _PortalFactoryType = Callable[[], AbstractContextManager[anyio.abc.BlockingPortal]]

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================== 354 passed, 1 warning in 5.45s ========================
warning: `VIRTUAL_ENV=/root/.cache/uv/builds-v0/.tmpK0esHe` does not match the project environment path `/opt/venv` and will be ignored; use `--active` to target the active environment instead

RESULT: PASS (uv run pytest exit code 0)
```

`test_engine.py` shows 2 passed (not skipped), so the engine tests ran in this environment.

## 2. Counts

| | Expected (red-proof §5) | Actual (pytest) | Match |
|---|---|---|---|
| Collected | 354 (312 + 42) | 354 (`collected 354 items`) | yes |
| Passed | 354 | 354 (`354 passed`) | yes |
| Failed / errors / skipped | 0 | 0 | yes |
| `tests/test_file_control.py` cases | 42 (static count) | 42 progress dots on its line; 354 - 312 baseline = 42 | yes |

The red-proof §5 static count of 42 is now confirmed by a pytest collection, so that
pending item is closed. Pytest reports only the total; the per-file 42 comes from the
progress line and from subtracting the baseline.

No test failed, so there is no failure output to quote. No positive test raised
`TacticsError`, so there is no sign of an invalid spec FEN (see §6).

## 3. Per-file comparison against `red-proof.md`

`red-proof.md` §2/§8 lists exactly one new test file.

| File | red-proof sha256 | current sha256 (`file_sha256`) | Status |
|---|---|---|---|
| `backend/tests/test_file_control.py` | `d0369ac1e52c64034a434b92c698733024e5e369220c6e0062e30d85420b0184` | `d0369ac1e52c64034a434b92c698733024e5e369220c6e0062e30d85420b0184` | **identical to `red-proof.md`** |

I also read the file with `file_read` before the run and compared it with the copy quoted in
`red-proof.md` §8. The text matches line for line, with no differing lines. This is
consistent with the sha256 match.

## 4. `git status --short`

Tool: `git_status` (coursetools_tester), run during this stage:

```
== git status --short (exit 0) ==
?? .eval-artifacts/runs/holdout-ho-02-2026-11-30.baseline.txt
?? backend/app/services/file_control.py
?? backend/tests/test_file_control.py
?? docs/orchestrator-runs/holdout-ho-02-2026-11-30/
```

This was captured before this report was written. The report itself is inside the
already-untracked run directory, so it does not add a line.

- New files under `backend/tests/` not listed in `red-proof.md`: **none**. The only
  untracked test file is `backend/tests/test_file_control.py`, which is listed.
- Modified tracked test files: **none** (no ` M` entries anywhere).
- Compared with the red-proof post-write status, the only new path is
  `backend/app/services/file_control.py`, the single production file the spec (§6) allows.
  No tracked file is modified.

## 5. Frontend

No path under `frontend/` appears in `git status --short`, so no frontend files changed.
`npm run build` (`suite: "build"`) was **not required and not run**. Lint (ruff or frontend)
is not part of this run (decision-009) and is reported as neither a pass nor a fail.

## 6. Spec FEN validity (red-proof §6 follow-up)

Red-proof §6 left the spec §5 `chess.Board(fen).is_valid()` scratch check **pending**.
This run gives indirect evidence. `file_control._parse_board` raises `TacticsError` when
`board.is_valid()` is False (read-only check of `file_control.py`). Every one of the 11 named
FENs is used in at least one positive test, and all of those tests passed. So
`is_valid()` returned True for all 11 named FENs through the production parser. This is
evidence from the green run, not the standalone scratch check the spec asked for. The
orchestrator or a human can decide whether that closes the item.

## 7. Notes

- The red proof is unchanged in this stage.
- The `spec.md` header still reads `Status: awaiting H1 approval (revision 1)` (already noted in
  red-proof §7). This is cosmetic and is not a test issue.
