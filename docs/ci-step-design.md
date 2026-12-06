# CI Step Design

How `.github/workflows/ci.yml` checks the ChessMind TDD harness. CI runs on every push to `main`, every pull request and on manual dispatch. The pipeline's own gates (G1 red proof, G2 green intact, G3 review) run inside orchestrated agent runs; CI checks what those runs depend on, and a human decides the merge (H2). Container jobs reuse one `chessmind-harness` image, built once per run and restored from the Actions cache.

## Step: Change classifier

- Does: Lists the changed files (the whole push or PR, not just the last commit) and sets three flags: `requires-governed-check` (agent definitions and settings, MCP servers and config, evals, CI itself, knowledge standards, contract docs and rubrics, run-agent launchers, image, compose file, egress filter), `touches-policy` (the policy, every allow-list and write scope, the code that enforces them, which MCP servers load, Claude settings and hooks, run-agent containers, network controls), and `touches-frontend` (`frontend/`).
- Input: git history.
- Produces: job outputs used by the steps below and the audit trail.
- Classification: always runs.
- Credentials: none.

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
- Classification: gating, runs its test only when `requires-governed-check` is true.
- Time limit: 5 minutes.
- Credentials: none.

## Step: ChessMind test suite (`chessmind-tests`)

- Does: Runs the deterministic eval harness (`eval/chessmind/test_artifact_checks.py`, `test_gate_and_rubric_integration.py`, `test_mcp_allowlists.py`: write-scope coverage of gate artifacts, the 18-check suite on committed transcripts, allow-list guards, witness routing) and the backend pytest suite.
- Input: whole repository, mounted read-only.
- Produces: `chessmind-harness-report.json`, `chessmind-backend-junit.xml`.
- Classification: gating, every run.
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
- Classification: advisory (`continue-on-error`), pull requests only; never a required check.
- Time limit: 15 minutes.
- Credentials: the `OPENROUTER_API_KEY` repository secret, passed to this step only. Without it the step records that no review ran and still succeeds.

## Step: Audit trail (`audit-trail`)

- Does: `scripts/build-audit-trail.py` combines the classifier flags, every job's result and the reports above into one JSON record.
- Input: artifacts from the earlier steps.
- Produces: `ci-audit-trail-<sha>.json`.
- Classification: required operational evidence; always runs, even when earlier steps fail.
- Credentials: none.
