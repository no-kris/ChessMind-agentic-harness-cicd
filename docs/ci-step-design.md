# CI Step Design

How `.github/workflows/ci.yml` checks the ChessMind TDD harness. CI runs on every push to `main`, every pull request and on manual dispatch. The pipeline's own gates (G1 red proof, G2 green intact, G3 review) run inside orchestrated agent runs; CI checks what those runs depend on, and a human decides the merge (H2). Container jobs reuse one `chessmind-harness` image, built once per run and restored from the Actions cache.

## Step: Classifier (`change-type-check`)

- Does: Runs first. Lists the changed files (the whole push or PR, not just the last commit), decides whether any could change agent behavior, and sets four flags: `affects-agent-behavior` (agent definitions, Claude settings and hooks, skills, MCP servers and config, memory, `CLAUDE.md`, evals and committed transcripts, contract docs and rubrics, CI and its scripts, image, compose file, egress filter), `touches-policy` (the policy, every allow-list and write scope, the code that enforces them, which MCP servers load, Claude settings and hooks, run-agent containers, network controls), `touches-backend` (`backend/`) and `touches-frontend` (`frontend/`). If the diff cannot be computed, every flag is true so no check is skipped by mistake. The flags are written to the job summary.
- Input: git history.
- Produces: job outputs used by the steps below and the audit trail. The policy gate and audit trail always run; the governed file check, ChessMind tests, frontend build and advisory review use the flags to skip work the change cannot affect.
- Classification: always runs.
- Credentials: none.

## Step: Pipeline integrity check (`pipeline-integrity`)

- Does: `scripts/check-pipeline-integrity.py` fails if the workflow is weakened: a gate (policy-gate, eval-gate, pipeline-integrity) or one of its steps set to continue-on-error, the audit trail no longer always running or missing a gate in its needs list, or the classifier removed.
- Input: `.github/workflows/ci.yml`.
- Produces: `pipeline-integrity-report.json`, in the same pytest JSON shape as the policy report: exit code, a summary (passed, failed, total), and one entry per check with its outcome and, on failure, the reason.
- Audit trail: listed in the audit-trail job's needs, so its result, whether its report arrived, and a summary of it appear in the audit record like the other reports.
- Classification: gating and permanent, every run. Like the policy gate, it protects an invariant the team agreed must always hold, so it is never a candidate for demotion to advisory.
- Required check: "Pipeline Integrity Check" (the job's display name) is a required status check in the branch protection for main, alongside "Policy Test Suite". Confirmed 2026-12-08 by reading the protection back from the GitHub API: required checks are Policy Test Suite and Pipeline Integrity Check, branches must be up to date, a pull request is required, and the rule applies to admins. A failing check therefore blocks the merge.
- Time limit: 5 minutes.
- Credentials: none.
- Verified: Ran the check on the real workflow (passes, 6 checks, exit 0), then on five deliberately weakened copies of it. Each failed with exit 1 and a message naming the problem: the policy gate set to continue-on-error; one step of the eval gate set to continue-on-error; the audit trail changed from always running to running only on success; pipeline-integrity removed from the audit trail's needs list; the classifier renamed. Run locally, not yet as a failed run on GitHub.

## Step: Policy test suite (`policy-gate`)

- Does: `eval/test_policy.py` confirms each `## Role:` section of `docs/governance-policy.md` agrees with agent frontmatter, `mcp/roles.allowlist.json`, `mcp/write_scopes.json`, the storage and retrieval allow-lists, the skill scope (`Skill` tool) and the per-role containers in `scripts/run-agent.*`; also that no Anthropic key is hardcoded here and this step is not `continue-on-error`.
- Input: whole repository, mounted read-only.
- Produces: `policy-report.json`.
- Classification: gating, every run.
- Time limit: 5 minutes.
- Credentials: none.

## Step: Governed file check (`governed-file-gate`)

- Does: `eval/test_governed_files.py` confirms the governance docs and the reviewer and audit-trail scripts exist.
- Input: whole repository, mounted read-only.
- Produces: `governed-file-report.json`.
- Classification: gating, runs its test only when `affects-agent-behavior` is true.
- Time limit: 5 minutes.
- Credentials: none.

## Step: ChessMind test suite (`eval-gate`)

- Does: Runs the deterministic eval harness (`eval/chessmind/test_artifact_checks.py`, `test_gate_and_rubric_integration.py`, `test_mcp_allowlists.py`: write-scope coverage of gate artifacts, the 18-check suite on committed transcripts, allow-list guards, witness routing) and the backend pytest suite.
- Input: whole repository, mounted read-only.
- Produces: `chessmind-harness-report.json`, `chessmind-backend-junit.xml`.
- Classification: gating, runs when `affects-agent-behavior` or `touches-backend` is true.
- Time limit: 15 minutes.
- Credentials: none. The model-backed rubric judge is not run in CI.

## Step: Frontend build (`frontend-build`)

- Does: `npm ci` and `npm run build` in `frontend/` on Node 22, the build the tester's green run requires when frontend files change (decision-009). No lint (decision-009).
- Input: `frontend/`.
- Produces: `frontend-build.log`.
- Classification: gating, runs only when `touches-frontend` is true.
- Time limit: 10 minutes.
- Credentials: none.

## Step: Advisory code review (`advisory-review`)

- Does: `scripts/run-reviewer.py` sends the changed files to a model through OpenRouter for an advisory review. The model is the repository variable `OPENROUTER_MODEL`, or `anthropic/claude-sonnet-5.5` if it is unset.
- Input: changed files from the classifier.
- Produces: `review-output.md` and `review-audit.json`.
- Classification: advisory (`continue-on-error`), pull requests that change agent behavior, `backend/` or `frontend/` only; never a required check.
- Time limit: 15 minutes.
- Credentials: the `OPENROUTER_API_KEY` repository secret, passed to this step only. Without it the step records that no review ran and still succeeds.

## Step: Audit trail (`audit-trail`)

- Does: `scripts/build-audit-trail.py` combines the classifier flags, every job's result and the reports above into one JSON record.
- Input: artifacts from the earlier steps.
- Produces: `ci-audit-trail-<sha>.json`.
- Classification: required operational evidence; always runs, even when earlier steps fail.
- Credentials: none.
