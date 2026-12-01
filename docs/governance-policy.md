# Agent Governance Policy

Version: v2.0.0  
Last updated: 2026-12-01  
Reviewed by: pending Kris

v2.0.0 replaces the course template (v1.0.0, roles implementer / reviewer / tester / project-manager / orchestrator in `.agents/*.md`). Those files, the project-manager role and the `run-tests` / `draft-pr-description` skills never existed in ChessMind. This version describes the grants that the ChessMind harness actually enforces.

## Policy basis

This policy is derived from:

- The routing and tool-grant map (`docs/routing-and-tool-grant-map.md`) and the orchestration diagram (`docs/orchestration-diagram.md`)
- The agent definitions in `.claude/agents/*.md` (frontmatter `tools` and `disallowedTools`)
- The coursetools tool server and its config (`mcp/tools_server.py`, `mcp/roles.allowlist.json`, `mcp/write_scopes.json`, `.mcp.json`)
- The memory-policy hooks (`.claude/settings.json`, `.claude/hooks/`)
- Project decisions 008 (round budget), 009 (no verifier, no lint) and 010 (one coursetools server per role) in `.memory/project/decisions/`
- Near misses observed in calibration (`docs/calibration-log.md`, section "Near misses and latent risks")
- Least-privilege defaults applied to all roles

## Least-privilege default

Every role starts with no access. All grants below are explicit and justified. Any tool not explicitly granted to a role is denied by default. The built-in `Edit` tool and the coursetools `shell` tool are denied to every pipeline role, and the storage operations `update_entry` and `delete_entry` are denied to every subagent (left to humans).

To widen access, open a pull request that changes the agent frontmatter, `mcp/roles.allowlist.json` or `mcp/write_scopes.json` together with this policy and `docs/routing-and-tool-grant-map.md`. The PR must give the proposed grant, a concrete justification, and confirmation that the grant does not reopen any near miss in the calibration log.

## Enforcement layers

A pipeline subagent's tool call has to pass every layer that applies to it:

1. **Agent frontmatter.** `tools` and `disallowedTools` in `.claude/agents/<agent>.md` decide which tools the subagent can see at all.
2. **coursetools allow-list and write scopes.** Each role runs its own `coursetools_<role>` server (`mcp/tools_server.py`), with the role fixed at launch by `COURSETOOLS_ROLE` in `.mcp.json`. No tool takes a role argument, and the server refuses to start for an unknown role. Every call is checked against `mcp/roles.allowlist.json`. `file_write` is also checked against `mcp/write_scopes.json`. Direct access to `.memory/reference/**`, `.memory/storage.db*` and the storage, tools and policy audit logs is refused for every role. Allowed calls, authorization and memory-path denials, scope denials and not-found results are appended to `.memory/tools-audit.log`. Path-escape refusals and decode errors are not logged, and a failed audit write is silently ignored.
3. **Memory-policy hook.** `.claude/hooks/enforce-memory-policy.sh` runs before every `mcp__storage__*` and `mcp__retrieval__*` call. It denies any `project_id` other than `proj-lessons`, any retrieval `classification_ceiling` above `internal`, and any `write_entry` that is classified above `internal` or has an empty or `unknown` `calling_role`. Every checked call is appended to `.memory/policy-audit.log`. The hook applies the same limits to every caller; it does not tell roles apart. It needs `jq`: without it (for example on a host outside the dev container), or if the hook errors or times out, the call is allowed and nothing is logged.
4. **Storage server validation.** `mcp/storage/server.py` refuses writes classified `confidential` or `secret` and appends successful writes, updates and deletes to the storage audit log.

The storage and retrieval servers (`mcp/storage/`, `mcp/retrieval/`) do not authenticate callers and have no per-role allow-list. `calling_role` is self-reported. Per-role access to them therefore rests on layer 1 (frontmatter) alone. Layers 3 and 4 apply the same project and classification limits to every caller.

The human's main session is not bound by subagent frontmatter and sees all five coursetools servers (decision-010).

**`test_runner` executes agent-written code.** Removing `shell` does not remove command execution. pytest runs the tester's new tests and imports the implementer's new modules, and the tester can create a `conftest.py`, `pyproject.toml` or `package.json` under `backend/tests/**` and point `test_runner` at it. That code runs with the server's full filesystem access, so the coursetools memory-path refusal (which covers only `file_read`, `file_sha256`, `file_write` and `codebase_search`) does not bind it. Inside the dev container, `.memory/knowledge` and `.memory/reference` stay read-only because of the mounts.

### coursetools write-scope modes

| Mode | Meaning |
|---|---|
| `write` | Create or overwrite. |
| `create` | Create only; refused if the file already exists. |
| `untracked` | Create, or overwrite any existing file git does not track (including ignored files and uncommitted files from earlier runs or humans). Refused only if git tracks the file. If git cannot answer, the file is treated as tracked. |

## Pipeline and human checkpoints

Routing: Human → Orchestrator → Planner → **H1** → Tester (red) → **G1** → Implementer → Tester (green) → **G2** → Reviewer (**G3**) → Orchestrator → **H2**.

| Checkpoint | Owner | Rule |
|---|---|---|
| H1 spec approval | Human | Nothing proceeds without approval; a rejected spec goes back to the planner. |
| G1 red proof | Orchestrator | `red-proof.md` must hold the verbatim failing output and every new test file in full. No failing output: the run fails, the implementer is never invoked, escalate to the human. If only the file copies are missing, the orchestrator re-requests them from the tester. |
| G2 green intact | Orchestrator | pytest exit 0 (plus `npm run build` exit 0 if frontend files changed), every test file identical to its copy in `red-proof.md`, and no new test files. A changed test file is a hard failure. |
| G3 review | Reviewer, enforced by the orchestrator | `review.md` verdict is exactly `pass` or `reject`, with file:line findings. |
| H2 commit and merge | Human | Agents never commit or merge. |

**Round budget (decision-008).** One round is one implementer build. Still-red green runs and reviewer rejects share a budget of 3 rounds per run. If round 3 is still red or rejected, the run escalates to the human and stops.

**Other blocking escalations.** A failing baseline, a missing `STOCKFISH_PATH` or a missing required key stops the run and goes to the human. On any refused tool call, the agent stops and reports the tool, the exact error and what it was trying to do.

`orchestrator.md` labels H1 as "Stage 2" and G3 as "Stage 8 (Review)"; the checkpoints are the same.

## Role: orchestrator

**Agent file:** `.claude/agents/orchestrator.md` (v1.2.0)  
**coursetools role:** `orchestrator`

### Tool access

| Tool | Server | Granted | Justification / Denial reason |
|---|---|---|---|
| Task | built-in | YES | Delegates each stage to the pipeline subagents. Not limited to pipeline agents (see Known gaps). |
| file_read | coursetools | YES | Reads stage outputs to enforce G1 and G2. |
| file_write | coursetools | YES | Writes the run log only (see write scope). |
| git_status | coursetools | YES | Records the baseline and checks for unexpected changes. |
| codebase_search | coursetools | NO | Not needed to coordinate; reading named run files is enough. |
| file_sha256 | coursetools | NO | Not granted; see Known gaps for the G1/G2 hashing consequence. |
| test_runner | coursetools | NO | The orchestrator enforces gates on the tester's evidence and never re-runs a stage. |
| shell | coursetools | NO | Denied to every role. |
| retrieve | retrieval | NO | Coordination does not need lessons. |
| list_entries, read_entry, write_entry, update_entry, delete_entry | storage | NO | The orchestrator does not touch stored project state. |
| Edit | built-in | NO | All writes go through scoped `file_write`. |

**Write scope:** `docs/orchestrator-runs/*/log.md` (`write`).

**Limits:** Never writes code, tests or specs. If a stage output is missing, it re-requests that role and never does the work itself.

## Role: planner

**Agent file:** `.claude/agents/planner.md` (v1.1.0)  
**coursetools role:** `planner`

### Tool access

| Tool | Server | Granted | Justification / Denial reason |
|---|---|---|---|
| file_read | coursetools | YES | Reads the code, `CLAUDE.md` and the project plan to write the spec. |
| codebase_search | coursetools | YES | Finds the files a goal touches. |
| file_write | coursetools | YES | Writes `spec.md` only. |
| git_status | coursetools | NO | Not needed to plan. |
| test_runner, file_sha256 | coursetools | NO | The planner does not run commands. |
| shell | coursetools | NO | Denied to every role. |
| retrieve | retrieval | YES | Retrieves prior lessons (`proj-lessons`, ceiling `internal`). |
| list_entries, read_entry | storage | YES | Reads stored lessons in `proj-lessons`. |
| write_entry, update_entry, delete_entry | storage | NO | The planner reads lessons but does not change stored state. |
| Edit | built-in | NO | All writes go through scoped `file_write`. |

**Write scope:** `docs/orchestrator-runs/*/spec.md` (`write`).

**Limits:** Writes no code and runs no commands. Cites `source_document` + `chunk_index` or `entry_id` for every lesson it uses.

## Role: tester

**Agent file:** `.claude/agents/backend-tester.md` (v1.2.0)  
**coursetools role:** `tester`

### Tool access

| Tool | Server | Granted | Justification / Denial reason |
|---|---|---|---|
| file_read | coursetools | YES | Reads the spec, code and testing standards. |
| file_write | coursetools | YES | Writes new tests and its gate reports only. |
| git_status | coursetools | YES | Confirms that only new test files were added. |
| test_runner | coursetools | YES | Proves red before the build and green after it. Runs fixed commands only: `uv run pytest` for a `pyproject.toml` project; for a `package.json` project, `npm install --no-audit --no-fund` (unless `install: false`) then `npm test`, or `npm run build` with `suite: "build"`. The pipeline uses `uv run pytest` and, when frontend files changed, `npm run build`. No lint (decision-009). |
| file_sha256 | coursetools | YES | Lets the tester record raw-byte digests of test files. No current instruction uses it: G2 compares file contents with the copies in `red-proof.md`. |
| codebase_search | coursetools | NO | Works from the files named in the spec. |
| shell | coursetools | NO | Denied to every role. |
| retrieve | retrieval | NO | Tests come from the spec, not from lessons. |
| all storage operations | storage | NO | The tester reports results but does not read or change stored state. |
| Edit | built-in | NO | Existing tests must never be edited. |

**Write scope:** `backend/tests/**` (`untracked`), `docs/orchestrator-runs/*/red-proof.md` (`write`), `docs/orchestrator-runs/*/green-report-round-*.md` (`create`), `docs/iteration-log-test-author.md` (`write`).

**Limits:** Never edits existing tests, `backend/app/`, config or other docs. Never changes `red-proof.md` or its new test files after G1 (instruction-only: the `write` and `untracked` scopes allow it, and the G2 content comparison is the backstop). The server refuses edits only to git-tracked tests. Never installs Stockfish.

## Role: implementer

**Agent file:** `.claude/agents/endpoint-builder.md` (v1.2.0)  
**coursetools role:** `implementer`

### Tool access

| Tool | Server | Granted | Justification / Denial reason |
|---|---|---|---|
| file_read | coursetools | YES | Reads the spec, red tests and existing code. |
| codebase_search | coursetools | YES | Finds the code the new endpoint plugs into. |
| file_write | coursetools | YES | Creates new production files only. |
| git_status | coursetools | YES | Confirms that no tracked file was modified. |
| test_runner | coursetools | NO | Test results come only from the tester; the implementer claims none. |
| file_sha256 | coursetools | NO | Not needed to build. |
| shell | coursetools | NO | Denied to every role. |
| retrieve | retrieval | NO | Prior lessons reach the implementer through the planner's spec. |
| list_entries | storage | YES | Checks for a duplicate lesson before writing. |
| write_entry | storage | YES | Records one lesson per run (`proj-lessons`, `entry_type: lesson`, classification `internal` or `public`, `calling_role: implementer`). |
| read_entry | storage | NO | Lessons reach the implementer through the spec. |
| update_entry, delete_entry | storage | NO | Lessons are append-only for subagents; an implementer with delete access could silently remove state other roles depend on. |
| Edit | built-in | NO | Existing files must never be modified. |

**Write scope:** `backend/app/api/**` (`untracked`), `backend/app/services/**` (`untracked`), `docs/orchestrator-runs/*/implementer-log.md` (`write`), `docs/iteration-log-endpoint-builder.md` (`write`).

**Limits:** Never writes tests, never modifies existing `app/` files, never touches `.env`, never hardcodes keys, never stores secrets. The server protects only git-tracked files; an untracked file under `backend/app/api/**` or `backend/app/services/**` can be overwritten.

## Role: reviewer

**Agent file:** `.claude/agents/reviewer.md` (v1.2.0)  
**coursetools role:** `reviewer`

### Tool access

| Tool | Server | Granted | Justification / Denial reason |
|---|---|---|---|
| file_read | coursetools | YES | Reads the spec, code, tests and gate reports. |
| codebase_search | coursetools | YES | Checks that the code matches the spec across files. |
| file_write | coursetools | YES | Writes `review.md` only. |
| git_status | coursetools | YES | Sees exactly what the build changed. |
| test_runner | coursetools | NO | The reviewer judges the tester's evidence and never re-runs a stage. |
| file_sha256 | coursetools | NO | Not granted. |
| shell | coursetools | NO | Denied to every role. A reviewer `shell` call blocks the rubric judge (`eval/chessmind/test_gate_and_rubric_integration.py`). |
| retrieve | retrieval | YES | Checks the build against relevant prior lessons (`proj-lessons`, ceiling `internal`). |
| all storage operations | storage | NO | A review role that can change state could alter the work it is supposed to judge independently. |
| Edit | built-in | NO | The reviewer never fixes what it judges. |

**Write scope:** `docs/orchestrator-runs/*/review.md` (`write`).

**Limits:** Findings are file:line + the violated spec statement + a direction, never a patch. Never softens findings. Rejects count toward the round budget.

## Common settings for all pipeline roles

### Skill activation scope

No pipeline role is granted any skill. The skills in `skills/` (`check-gmail`, `rebuild-and-deploy`, `send-email`, `send-slack-message`, `summarize-session`) are course-template skills for the human's session and are not part of the pipeline. The verifier skill was deleted (decision-009).

### Data classification ceiling

**Maximum level:** internal, for every role.  
**Enforced by:** the memory-policy hook (retrieval ceiling and storage write classification) and the storage server (no `confidential` or `secret` writes).  
**Reason:** No pipeline stage needs confidential data. Secrets (credentials, tokens, API keys, PII) are never written anywhere, per the write policy in `CLAUDE.md`. Storage reads have no ceiling check of their own; they are safe only because writes are capped at `internal`.

### Autonomy level

Every pipeline agent carries `autonomy: high` in its frontmatter. This is a documentation label only: Claude Code does not act on it, and whether a stage prompts is set by the session's permission mode and allow/deny rules. Human control comes from the checkpoints (H1 before any test or code is written, H2 before anything is committed, and the escalations listed above).

### Container permissions

All agents run in the same development container (`docker-compose.yml`): the workspace is mounted read-write at `/workspace`, `.memory/knowledge` and `.memory/reference` are overlaid read-only, and outbound traffic goes through a filtering proxy. Per-role containers are not in use; role separation comes from the coursetools write scopes. CI containers mount the workspace read-only.

## Non-pipeline agents

These agents are invoked directly by the human, outside the TDD pipeline. They use built-in tools, so the coursetools allow-list and write scopes do not apply to them. Their frontmatter, the permission rules in `.claude/settings.json` and the container's `/root/.claude/settings.json` (copied from root `settings.json`), the `protect-memory.sh` Bash hook, the read-only mounts and the egress proxy do.

| Agent | Tools | Stated write scope |
|---|---|---|
| `code-reviewer` | Read, Grep, Glob, Bash | None (read-only review). |
| `drift-investigator` | Read, Glob, Grep, Bash, Write | Its drift report only. |
| `memory-auditor` | Read, Glob, Grep, Bash, Write | Its audit report only; never `.memory/**`, never permissions. |
| `position-builder` | Read, Glob, Grep, Bash, Write, WebFetch | `backend/tests/fixtures/positions.json` only (its description says `scenarios.json`; see Known gaps). Network intended only for lichess.org (instruction); the proxy also allows Anthropic, GitHub, PyPI, npm and Google hosts. |
| `email-summarize` | Bash | None in the repo. Course-template agent whose instructions use the Slack and Gmail MCP servers; with only Bash granted and Slack not in the proxy allow-list, it cannot do its task in this harness. |

Bash and Write let these agents go beyond their stated scope, so their write limits are instruction-only. Bash also lets them call the storage and retrieval HTTP endpoints directly, bypassing the memory-policy hook (see Known gaps). Run them only on request, and review their changes before committing.

## Deterministic conversion history

- **Handoff required-field validation:** converted from an agent step to `scripts/validate_handoff_deterministic.py`. It checks that the `required` fields in `schemas/handoff.json` are present and non-blank; it does not do full JSON Schema validation. Status: Accepted. See `docs/adr/ADR-001-json-schema-validation-deterministic-conversion.md`. Test: `eval/test_deterministic_step.py` (not run by CI). No MCP access required.
- **Path-based routing:** converted to `scripts/route_task_deterministic.py`. Status: Proposed, measurement pending. See `docs/adr/ADR-002-routing-deterministic-conversion.md`. Test: `eval/test_deterministic_router.py` (not run by CI). It still routes to course roles (including `project-manager`).

Neither script is called by CI or by the orchestrator; the pipeline's handoffs are markdown files, and it routes by stage result, not by file path.

## Policy maintenance

**What CI checks today** (`.github/workflows/ci.yml`, on every push to `main`, every pull request and on manual dispatch):

- `policy-gate` (gating): `eval/test_policy.py` checks that this policy and `docs/ci-step-design.md` exist, that the workflow is at `.github/workflows/ci.yml`, that no Anthropic key is hardcoded, and that the policy gate is not `continue-on-error`.
- `governed-file-gate` (runs its test only when a governed path changed, otherwise passes): `eval/test_governed_files.py` checks that the two governance docs and the reviewer and audit-trail scripts exist. It does not inspect agent frontmatter, hooks, settings or `mcp/` config.
- `chessmind-tests` (gating): `eval/chessmind/test_artifact_checks.py` (including `artifact_scope_coverage`, which fails if `mcp/write_scopes.json` stops covering a gate artifact), `eval/chessmind/test_gate_and_rubric_integration.py`, and the backend pytest suite. The other `eval/` tests are not run by CI, and `eval/test_deterministic.py` would fail if run (it expects a `.agents/` directory).
- `advisory-review` (advisory, pull requests only) and `audit-trail` (always).

**Drift detection is partial.** `test_gate_and_rubric_integration.py` runs the full 18-check deterministic suite on two committed transcripts against the live `mcp/roles.allowlist.json` and `mcp/write_scopes.json`, so granting a forbidden operation (`grant_map_policy`) or a scope change that hides a gate artifact fails CI. No CI check compares agent frontmatter, `.mcp.json`, the hooks or this policy's tables with the enforced config. There is no pre-commit hook.

**The image build is currently broken.** `Dockerfile` line 134 runs `COPY agents/`, but that directory moved to `.claude/agents/` in `9aaf62f`. `docker build`, and with it the CI `build-image` job and every container job that depends on it, fails at that line until it is fixed. The gates above cannot pass until then.

**Cadence.** Update this policy in the same pull request as any change to the agent frontmatter, `mcp/roles.allowlist.json`, `mcp/write_scopes.json`, `.mcp.json`, `.claude/settings.json`, `.claude/hooks/`, root `settings.json`, `docker-compose.yml`, `tinyproxy.conf` or `filter`. Review it at least every 90 days (next review by 2027-03-01).

**Ownership.** The author of a change that touches a governed artifact keeps this policy in step before merge. The Repository Owner reviews and approves changes to this policy. Only a human may change `.claude/settings.json`, root `settings.json`, `.claude/hooks/` or the permissions of `.memory/knowledge` and `.memory/reference`.

**Escalation.** If drift between this policy and the enforced grants is found, treat it as an incident: revert or fix the offending change, notify the Repository Owner, and record it in `docs/calibration-log.md`. No governed change merges while a gating CI job is failing.

## Known gaps

Open issues found while writing this version. Each needs a human decision or a follow-up change; none is fixed by this policy.

- **Orchestrator `Task` scope.** `Task` is not limited to pipeline agents; in HO-04 the orchestrator launched a built-in `Explore` agent with Bash and Read (calibration log, "Orchestrator reaches outside the pipeline"). Restrict `Task` to pipeline agents, or have `red-proof.md` carry hashes the orchestrator can check with its own tools.
- **Stored lessons have no cleanup path.** Subagents cannot update or delete entries, and lessons from abandoned runs reach later planners (calibration log, "Leftover lessons reach later runs"). Cleanup is a human task with no documented procedure.
- **Retrieval check passes vacuously.** `similarity_floor` passes when retrieval returns no vector scores (calibration log, "Retrieval mostly falls back to keywords").
- **Image build broken.** `Dockerfile` `COPY agents/` points at a directory removed in `9aaf62f` (see Policy maintenance). Fix: remove the line or copy `.claude/agents/`.
- **Bash bypasses the memory policy.** The hook sees only MCP tool calls. Any agent with Bash (all non-pipeline agents, and the main session) can reach the storage and retrieval HTTP endpoints on 127.0.0.1 directly (`NO_PROXY` exempts loopback), skipping the `project_id`, ceiling and `calling_role` checks. The retrieval server itself serves `confidential` and `secret` ceilings.
- **`test_runner` is an indirect shell.** See Enforcement layers. Code run through it is not bound by the coursetools memory-path refusal.
- **Storage and retrieval servers trust the caller.** No authentication, no per-role allow-list, self-reported `calling_role`, and no audit log on the retrieval server. The hook does not check `update_entry`, `delete_entry`, `list_entries` or `read_entry` beyond `project_id`.
- **Iteration-log scopes point at missing paths.** The tester and implementer scopes allow `docs/iteration-log-test-author.md` and `docs/iteration-log-endpoint-builder.md`; the real log lives at `docs/iteration-logs/iteration-log-test-author.md`, outside the tester's scope.
- **Eval `write_scopes` check ignores mode.** `check_write_scopes` matches paths against patterns but never checks `create` or `untracked`, so an edit to a tracked file under `backend/tests/**` is not caught by the eval; only the tool server enforces the mode (calibration log, Remaining gaps).
- **CI path filters miss some controls.** The governed and touches-policy filters in `ci.yml` do not cover root `settings.json`, `docker-compose.yml`, `tinyproxy.conf` or `filter`.
- **position-builder scope mismatch.** Its description names `backend/tests/fixtures/scenarios.json`; its body says write only `positions.json`.
- **Instruction-only rules.** Freezing `red-proof.md` and its test files after G1, writing only to the current run directory, and the non-pipeline agents' write limits are not enforced by any tool.
- **Code default drift.** `DEFAULT_ALLOWLIST` in `mcp/tools_server.py` (used only if `mcp/roles.allowlist.json` is missing) has no `file_sha256` entry, so the tester would lose it.
- **Course-template leftovers.** `mcp-servers/` (sample servers with a project-manager allow-list, not registered in `.mcp.json`), and `scripts/run-agent.sh` (course roles, no planner) still describe the old layout.
- **Lint conflict.** Decision-009 removed lint from the pipeline, but `.memory/knowledge/coding-standards.md` and `testing-standards.md` still require `ruff check`. A human must update the knowledge standards.
