# Holdout measurement 2026-11-30

Reserved directory for one pass of the locked holdout set (`docs/holdout-task-set.md`,
HO-01 to HO-06) against one frozen system version.

- System version: git tag `holdout-2026-11-30`. No prompt, routing, scope, tool, rubric or test
  changes are allowed during the pass.
- One fresh Claude Code conversation per task (no `--continue` or `--resume`).
- A failed task is recorded, and the pass continues. Nothing is fixed or rerun during the pass.
- Per task: `<HO-ID>/eval/` holds the transcript, audit slices, raw session, deterministic output
  and rubric-suite output. `<HO-ID>/outputs/` holds the files the run created or changed, moved
  out of the tree. `<HO-ID>/summary.json` records ids and exit codes.
- Evaluation: `python .eval-artifacts/holdout-2026-11-30/evaluate.py <HO-ID> <root_agent_id>`,
  run inside the container from `/workspace`.
