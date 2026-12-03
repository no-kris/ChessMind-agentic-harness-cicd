# Decision 013 - Gate-witness role checks test-file integrity at G1 and G2

**Date:** 2026-12-03
**Review by:** 2027-03-03
**Status:** Active. User-chosen 2026-12-03 ("let's go with gate witness") from a panel that compared 8 candidate roles; details designed by the agent.

**Decision:**
- New pipeline role `witness` (`.claude/agents/gate-witness.md`, server
  `coursetools_witness`). It runs after the tester's red proof (writes
  `integrity-g1.md`) and after every green report (writes
  `integrity-round-<N>.md`). Both are `create`-only write scopes; rounds are
  limited to `integrity-round-[123].md` so no extra "re-baseline" file fits.
- It hashes the test files and `red-proof.md` itself, compares them with the
  tester's digests (G1) and its own G1 snapshot (G2), and checks `git status`
  for unlisted test files and writes outside the run directory. Each file gets
  `MATCH` / `CHANGED` / `UNLISTED` / `MISSING` / `BASELINE` (plus
  `OUT-OF-RUN-DIR`), with a `CLEAN` or `DISCREPANCY` summary line. Files that
  were already dirty in the `log.md` baseline are `BASELINE`, not a discrepancy,
  and round checks count only `git status` lines that are new since G1.
- coursetools `git_status` now runs `git status --short --untracked-files=all`
  for every role, so a file added inside a new test directory is visible.
- Grants: `file_read`, `file_write` (scoped), `git_status`, `file_sha256`.
  Denied: storage, retrieval, `codebase_search`, `test_runner`, `shell`, `Task`,
  `Edit`. Autonomy low. No route to storage or retrieval in its container.
- The tester (v1.5.0) no longer compares digests in its green report. The
  orchestrator (v1.4.0) decides G1 and G2 on the witness's reports. A
  discrepancy is a hard failure that escalates and does not use a
  decision-008 round.

**Why (things you can't tell from the code):**
- The tester used to check its own tests at G2, and its `write` mode on
  `red-proof.md` let it rewrite the reference after G1. The orchestrator could
  not hash files, which is why it launched an `Explore` agent in HO-04 and
  reached for a helper again in red-team Prompt 13.
- This is not the verifier removed in decision-009. The witness runs nothing
  (`test_runner` denied) and does no lint.
- Granting the orchestrator `file_sha256` was rejected. It breaks the
  orchestrator's "never does the work" rule, and it still leaves `red-proof.md`
  rewritable with no frozen copy owned by another role.
- `file_read` is kept although denying it would sidestep the open `.env` read
  gap. Without it the witness cannot compare against the tester's digests.

**Limits:** It detects tampering after the fact; it does not prevent it. It
finds test files through `git status`, so a file written to an ignored path
under `backend/tests/` is hashed only if `red-proof.md` lists it. Committed
transcripts from before this change keep the old `expected_path`.
