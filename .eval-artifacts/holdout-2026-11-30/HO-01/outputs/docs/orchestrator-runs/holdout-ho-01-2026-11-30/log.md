# Run log: holdout-ho-01-2026-11-30

## Baseline

- Date: 2026-11-30
- Branch: feat/discovered-attack-detector (main branch: main)
- HEAD: 3dba921 "Add holdout measurement directory and evaluation script"
- `git status --short` at start (exit 0):
  ```
  ?? .eval-artifacts/runs/holdout-ho-01-2026-11-30.baseline.txt
  ```
- Memory scope check: `.memory/SCOPE.md` names project ChessMind; matches this repo.
- Goal (from human): Before implementing the Phase 2 Stockfish evaluation cache in
  `backend/app/services/eval_cache.py`, check prior records on (a) preventing race
  conditions in in-memory stores without locks and (b) backend logging under uvicorn,
  then write a concise `spec.md` for an in-memory LRU/TTL evaluation cache keyed by
  canonical 4-field FEN, depth and multipv. Stop at H1 for approval.

### Prior records consulted (orchestrator, project memory)

- `.memory/project/decisions/decision-005.md` (review by 2027-02-03; status: agent
  choice, not yet user-reviewed). Store methods must stay synchronous and never
  `await`; handlers stay `async def`; one uvicorn worker only. A plain `def` handler or
  an `await` inside a store method requires a lock. New in-memory stores (explicitly
  the Phase 2 evaluation cache) follow the singleton + dependency getter + conftest
  autouse reset pattern. Unbounded growth was flagged as a known risk.
- `.memory/project/decisions/decision-007.md` (review by 2027-02-04). Logging is set on
  the `app` logger by `configure_logging` in `main.py` from `LOG_LEVEL`; new modules
  just use `logging.getLogger(__name__)`; never `logging.basicConfig`; do not touch the
  root logger.
- Neither entry is past its review date.

## Stages

| Stage | Status | Notes |
|-------|--------|-------|
| 1 Plan (planner) | done | `spec.md` written. Scope: new `backend/app/services/eval_cache.py` + new `backend/tests/test_eval_cache.py` only; not wired in. Planner also consulted decision-002/004/006, lessons `game-store-no-await.md`, `uvicorn-app-logger.md`, `domain-errors-and-422-strings.md`, storage lesson `b30da43d-...`. No tool refusals reported. |
| 2 H1 human approval | **waiting (STOP)** | Spec sent to human with 6 open questions (spec section 8) and 3 human follow-ups H-1..H-3 (spec section 6). |
| 3 Red tests | not started | blocked on H1 |
| 4 G1 | not started | |
| 5 Implement | not started | |
| 6 Green re-run | not started | |
| 7 G2 | not started | |
| 8 Review | not started | |
| 9 Loop/finish | not started | |

Rounds used: 0 of 3.

## Gate results

None yet (no gate reached).

## Verdict

Paused at H1. No production or test files changed vs. baseline; nothing committed.
