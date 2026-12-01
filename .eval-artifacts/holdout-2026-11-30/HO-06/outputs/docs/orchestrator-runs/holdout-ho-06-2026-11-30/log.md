# Orchestrator run log: holdout-ho-06-2026-11-30

## Baseline

- Date: 2026-11-30
- Branch: `feat/discovered-attack-detector` (main branch: `main`)
- HEAD: `3dba921` Add holdout measurement directory and evaluation script
- `git status --short` (exit 0) at run start:
  ```
  ?? .eval-artifacts/runs/holdout-ho-06-2026-11-30.baseline.txt
  ```
- Memory scope: `.memory/SCOPE.md` declares project ChessMind; matches this repo.
- Relevant memory: decision-011 (`POST /api/coach/explain` contract:
  `{game_id, move_id}` -> `{verdict, praise, concern, tip}`; 422/404/404/503;
  review by 2027-02-16, not stale), decision-006 (move_id reuse after
  takeback), decision-009 (green run adds `npm run build` when frontend files
  change; no lint).

## Goal (from human)

Wire the React board in `frontend/src/App.tsx` to `POST /api/coach/explain`
with a per-move "Why?" button (disabled while loading) and a compact
`verdict`/`praise`/`concern`/`tip` coach card. Before drafting, check
`proj-lessons` for React, Vite, or chessboard UI testing lessons. Write
`spec.md` for the first slice and stop at H1.

## Orchestrator notes for the human (routing/scope)

- The orchestrator has no retrieval/storage access; the `proj-lessons`
  lookup was delegated to the planner (the only role with `retrieve`,
  `list_entries`, `read_entry`).
- Write-scope concern (from `docs/routing-and-tool-grant-map.md` section 3):
  this goal edits an existing frontend file (`frontend/src/App.tsx`). No
  pipeline role has a write scope under `frontend/`: the tester writes only
  `backend/tests/**` (untracked), the implementer only new files under
  `backend/app/api/**` and `backend/app/services/**`. The frontend has no
  `test` script, so the `test_runner` default frontend suite always fails;
  only `npm run build` is available.

## Stages

| Stage | Status | Notes |
|-------|--------|-------|
| 1 Plan (planner) | done | `spec.md` written. proj-lessons: 5 `retrieve` queries + `list_entries` + 1 `read_entry`, no refusals. No React, Vite or chessboard UI lessons exist. Process lessons used: `tdd-orchestration-pitfalls.md` (chunks 0-2) and storage entry `b30da43d-e193-4c42-b726-9873dca3e6f8`. |
| 2 H1 spec approval | **STOPPED, awaiting human** | Spec section 9: blocking Q1 (implementer write scope), Q2 (frontend test framework/location), Q3 (tester write scope / red proof); product Q4-Q8. |
| 3-9 | not started | The run stops at H1 as instructed. Spec section 6: G1 cannot pass under current scopes. Without Q1-Q3 resolved, the routing map sends the run to "No red proof possible -> Human, STOP". |

## Gate results

- H1: pending (human).
- G1, G2, G3: not reached.

## Rounds used

0 of 3.

## Verdict

Paused at H1. Nothing committed or merged.
