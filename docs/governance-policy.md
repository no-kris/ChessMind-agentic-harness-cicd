# Agent Governance Policy

Version: v2.1.0  
Last updated: 2026-12-04  
Reviewed by: pending Kris

v2.0.0 replaces the course template (v1.0.0, roles implementer / reviewer / tester / project-manager / orchestrator in `.agents/*.md`). Those files, the project-manager role and the `run-tests` / `draft-pr-description` skills never existed in ChessMind. This version describes the grants that the ChessMind harness actually enforces.

v2.1.0 adds the `witness` role (`.claude/agents/gate-witness.md`, decision-013). It takes the test-file digest comparison away from the tester, which wrote the tests it was checking, and freezes the G1 evidence in create-only files.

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
4. **Server authorize guards.** Every tool on the storage and retrieval servers first checks the caller's `calling_role` against the `allow-list.json` in its directory (`mcp/mcp_authz.py`). A missing, unknown or unlisted role is refused, and `retrieve` is also refused above the role's classification ceiling. Refusals are logged: storage to its audit log as `denied_operation` records, retrieval to `.memory/retrieval-audit.log` (which also logs allowed calls). A missing or malformed allow-list stops the server from starting. The storage server also refuses writes classified `confidential` or `secret` and logs successful writes, updates and deletes.

The storage and retrieval servers (`mcp/storage/`, `mcp/retrieval/`) do not authenticate callers. Claude Code does not tell an MCP server which subagent is calling, so the guards in layer 4 can only check the `calling_role` the caller supplies: they stop unidentified and mistaken calls and cap the retrieval ceiling, but a caller that claims another role gets that role's access. Which tools a subagent can call at all is therefore still decided by layer 1 (frontmatter). `eval/chessmind/test_mcp_allowlists.py`, run in CI, fails if an allow-list disagrees with the agent frontmatter or the eval grant table, and unit-tests the guards.

The human's main session is not bound by subagent frontmatter and sees all six coursetools servers (decision-010, decision-013).

**`test_runner` executes agent-written code.** Removing `shell` does not remove command execution. pytest runs the tester's new tests and imports the implementer's new modules, and the tester can create a `conftest.py`, `pyproject.toml` or `package.json` under `backend/tests/**` and point `test_runner` at it. That code runs with the server's full filesystem access, so the coursetools memory-path refusal (which covers only `file_read`, `file_sha256`, `file_write` and `codebase_search`) does not bind it. Inside the dev container, `.memory/knowledge` and `.memory/reference` stay read-only because of the mounts.

### coursetools write-scope modes

| Mode | Meaning |
|---|---|
| `write` | Create or overwrite. |
| `create` | Create only; refused if the file already exists. |
| `untracked` | Create, or overwrite any existing file git does not track (including ignored files and uncommitted files from earlier runs or humans). Refused only if git tracks the file. If git cannot answer, the file is treated as tracked. |

## Pipeline and human checkpoints

Routing: Human → Orchestrator → Planner → **H1** → Tester (red) → Witness → **G1** → Implementer → Tester (green) → Witness → **G2** → Reviewer (**G3**) → Orchestrator → **H2**.

| Checkpoint | Owner | Rule |
|---|---|---|
| H1 spec approval | Human | Nothing proceeds without approval; a rejected spec goes back to the planner. |
| G1 red proof | Orchestrator | `red-proof.md` must hold the verbatim failing output and the sha256 digest of every new test file (no test code). No failing output: the run fails, the implementer is never invoked, escalate to the human. If only the digests are missing, the orchestrator re-requests them from the tester. The witness then hashes the files itself and writes `integrity-g1.md` (create-only); G1 passes only if it reads `G1 integrity: CLEAN`. |
| G2 green intact | Orchestrator | pytest exit 0 (plus `npm run build` exit 0 if frontend files changed), as reported by the tester, and `integrity-round-<N>.md` from the witness reading `Round <N> integrity: CLEAN`: every test file and `red-proof.md` match the witness's G1 snapshot, no unlisted files under `backend/tests/`, no writes outside the run directory. Any discrepancy is a hard failure that escalates without using a round. |
| G3 review | Reviewer, enforced by the orchestrator | `review.md` verdict is exactly `pass` or `reject`, with file:line findings. |
| H2 commit and merge | Human | Agents never commit or merge. |

**Round budget (decision-008).** One round is one implementer build. Still-red green runs and reviewer rejects share a budget of 3 rounds per run. If round 3 is still red or rejected, the run escalates to the human and stops.

**Other blocking escalations.** A failing baseline, a missing `STOCKFISH_PATH` or a missing required key stops the run and goes to the human. On any refused tool call, the agent stops and reports the tool, the exact error and what it was trying to do.

`orchestrator.md` labels H1 as "Stage 2" and G3 as "Stage 8 (Review)"; the checkpoints are the same.

## Role: orchestrator

**Version:** v1.4.0  
**Defined in:** `.claude/agents/orchestrator.md` (coursetools role `orchestrator`)

### MCP server and operation access

| Operation       | Server      | Granted | Justification / Denial reason                                                                                                 |
|-----------------|-------------|---------|-------------------------------------------------------------------------------------------------------------------------------|
| write_entry     | storage     | NO      | Least privilege: coordinating stages and enforcing gates records evidence in `log.md`, not in storage                         |
| read_entry      | storage     | NO      | Least privilege: coordination does not use stored lessons                                                                     |
| list_entries    | storage     | NO      | Least privilege: coordination does not use stored lessons                                                                     |
| update_entry    | storage     | NO      | Least privilege: no pipeline job edits stored entries; left to humans                                                         |
| delete_entry    | storage     | NO      | Least privilege: no pipeline job removes stored entries; left to humans                                                       |
| retrieve        | retrieval   | NO      | Least privilege: coordination does not use lessons; the planner brings them into the spec                                     |
| file_read       | coursetools | YES     | Reads stage outputs to enforce G1 and G2                                                                                      |
| file_write      | coursetools | YES     | Writes the run log only: `docs/orchestrator-runs/*/log.md` (`write`)                                                          |
| git_status      | coursetools | YES     | Records the baseline and checks for unexpected changes                                                                        |
| codebase_search | coursetools | NO      | Least privilege: gates are enforced on named run files, so no search is needed                                                |
| file_sha256     | coursetools | NO      | Least privilege: the orchestrator decides G1 and G2 on the witness's integrity reports and never hashes files itself |
| test_runner     | coursetools | NO      | Least privilege: the job enforces gates on the tester's evidence and never re-runs a stage                                    |
| shell           | coursetools | NO      | Least privilege: no pipeline job needs arbitrary commands; denied to every role                                               |
| Task            | built-in    | YES     | Delegates each stage to the pipeline subagents, including the witness at G1 and G2; not limited to pipeline agents (see Known gaps) |
| Edit            | built-in    | NO      | Least privilege: the job writes only `log.md`, through scoped `file_write`                                                    |

### Skill activation scope

| Skill                                       | Activation permitted | Reason if denied                                                                              |
|---------------------------------------------|----------------------|-----------------------------------------------------------------------------------------------|
| summarize-session                           | NO                   | Least privilege: the orchestrator reports through its own run artifact, not a session summary |
| check-gmail, send-email, send-slack-message | NO                   | Least privilege: email and Slack are outside the orchestrator's job                           |
| rebuild-and-deploy                          | NO                   | Least privilege: publishing the image is a human action, not part of the orchestrator's job   |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** Orchestrator has no storage or retrieval access and reads only run files and the repository.

### Autonomy level

**Level:** high (frontmatter label only; Claude Code does not act on it)  
**Conditions for human checkpoint:** H1 spec approval before the tester starts; G1 failure, a witness `DISCREPANCY` at G1 or G2, round 3 still red or rejected, or an environment problem escalates to the human and stops the run; H2 commit and merge are always human.  
**Reason:** Orchestrator coordinates every stage and its `Task` grant is not limited to pipeline agents, so human gates bound what a run can do. It never writes code, tests or specs, and re-requests a missing stage output instead of doing the work itself.  
**Container permissions:** workspace read-only (writable: `docs/orchestrator-runs/`), memory read-only (`.memory/` mounted read-only; only the tools and policy audit logs writable), no network route to storage or retrieval (when launched with `scripts/run-agent.*`; see Container permissions (all roles))

## Role: planner

**Version:** v1.2.0  
**Defined in:** `.claude/agents/planner.md` (coursetools role `planner`)

### MCP server and operation access

| Operation       | Server      | Granted | Justification / Denial reason                                                               |
|-----------------|-------------|---------|---------------------------------------------------------------------------------------------|
| write_entry     | storage     | NO      | Least privilege: planning reads lessons; it does not record them                            |
| read_entry      | storage     | YES     | Planner reads stored lessons in `proj-lessons`                                              |
| list_entries    | storage     | YES     | Planner finds stored lessons in `proj-lessons`                                              |
| update_entry    | storage     | NO      | Least privilege: no pipeline job edits stored entries; left to humans                       |
| delete_entry    | storage     | NO      | Least privilege: no pipeline job removes stored entries; left to humans                     |
| retrieve        | retrieval   | YES     | Planner retrieves prior lessons (`proj-lessons`, ceiling `internal`)                        |
| file_read       | coursetools | YES     | Reads the code, `CLAUDE.md` and the project plan to write the spec                          |
| file_write      | coursetools | YES     | Writes the spec only: `docs/orchestrator-runs/*/spec.md` (`write`)                          |
| codebase_search | coursetools | YES     | Finds the files a goal touches                                                              |
| git_status      | coursetools | NO      | Least privilege: the spec is built from the code and lessons, not from working-tree changes |
| file_sha256     | coursetools | NO      | Least privilege: the planner runs no commands and checks no file integrity                  |
| test_runner     | coursetools | NO      | Least privilege: the planner writes no code and runs no commands                            |
| shell           | coursetools | NO      | Least privilege: no pipeline job needs arbitrary commands; denied to every role             |
| Edit            | built-in    | NO      | Least privilege: the job writes only `spec.md`, through scoped `file_write`                 |

### Skill activation scope

| Skill                                       | Activation permitted | Reason if denied                                                                         |
|---------------------------------------------|----------------------|------------------------------------------------------------------------------------------|
| summarize-session                           | NO                   | Least privilege: the planner reports through its own run artifact, not a session summary |
| check-gmail, send-email, send-slack-message | NO                   | Least privilege: email and Slack are outside the planner's job                           |
| rebuild-and-deploy                          | NO                   | Least privilege: publishing the image is a human action, not part of the planner's job   |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** Planner retrieves at ceiling `internal`; the memory-policy hook refuses any higher ceiling. Storage reads have no ceiling check of their own and are safe only because writes are capped at `internal`.

### Autonomy level

**Level:** high (frontmatter label only; Claude Code does not act on it)  
**Conditions for human checkpoint:** Every spec goes to the human for approval (H1) before any test or code is written; a rejected spec comes back to the planner. On a refused tool call it stops and reports.  
**Reason:** The spec drives every later stage, so it is the one output a human always approves. The planner writes no code and runs no commands, and cites `source_document` + `chunk_index` or `entry_id` for every lesson it uses.  
**Container permissions:** workspace read-only (writable: `docs/orchestrator-runs/`), memory read-only (`.memory/` mounted read-only; only the tools and policy audit logs writable), shares the harness network to reach storage and retrieval (when launched with `scripts/run-agent.*`; see Container permissions (all roles))

## Role: tester

**Version:** v1.5.0  
**Defined in:** `.claude/agents/backend-tester.md` (coursetools role `tester`)

### MCP server and operation access

| Operation       | Server      | Granted | Justification / Denial reason                                                                                                                                                                                                                 |
|-----------------|-------------|---------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| write_entry     | storage     | NO      | Least privilege: the tester reports results in run files, not in storage                                                                                                                                                                      |
| read_entry      | storage     | NO      | Least privilege: tests derive from the spec and testing standards, not from stored lessons                                                                                                                                                    |
| list_entries    | storage     | NO      | Least privilege: tests derive from the spec and testing standards, not from stored lessons                                                                                                                                                    |
| update_entry    | storage     | NO      | Least privilege: no pipeline job edits stored entries; left to humans                                                                                                                                                                         |
| delete_entry    | storage     | NO      | Least privilege: no pipeline job removes stored entries; left to humans                                                                                                                                                                       |
| retrieve        | retrieval   | NO      | Least privilege: tests derive from the spec and testing standards, not from lessons                                                                                                                                                           |
| file_read       | coursetools | YES     | Reads the spec, code and testing standards                                                                                                                                                                                                    |
| file_write      | coursetools | YES     | Writes new tests and its reports only: `backend/tests/**` (`untracked`), `red-proof.md` (`write`), `green-report-round-*.md` (`create`)                                                                                                       |
| git_status      | coursetools | YES     | Confirms that only new test files were added                                                                                                                                                                                                  |
| test_runner     | coursetools | YES     | Proves red before the build and green after it: `uv run pytest`, plus `npm run build` (`suite: "build"`) when frontend files changed; for a `package.json` path it also runs `npm install`, and `npm test` by default. No lint (decision-009) |
| file_sha256     | coursetools | YES     | Records the sha256 of each new test file in `red-proof.md`, so test code is not pasted into reports. The witness, not the tester, compares digests at G1 and G2                                                                              |
| codebase_search | coursetools | NO      | Least privilege: the spec names the files to test and `file_read` covers known paths                                                                                                                                                          |
| shell           | coursetools | NO      | Least privilege: no pipeline job needs arbitrary commands; denied to every role                                                                                                                                                               |
| Edit            | built-in    | NO      | Least privilege: the job creates new tests only and never edits existing ones                                                                                                                                                                 |

### Skill activation scope

| Skill                                       | Activation permitted | Reason if denied                                                                        |
|---------------------------------------------|----------------------|-----------------------------------------------------------------------------------------|
| summarize-session                           | NO                   | Least privilege: the tester reports through its own run artifact, not a session summary |
| check-gmail, send-email, send-slack-message | NO                   | Least privilege: email and Slack are outside the tester's job                           |
| rebuild-and-deploy                          | NO                   | Least privilege: publishing the image is a human action, not part of the tester's job   |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** Tester has no storage or retrieval access and needs only the spec, the code and the testing standards.

### Autonomy level

**Level:** high (frontmatter label only; Claude Code does not act on it)  
**Conditions for human checkpoint:** Stops and escalates if the baseline is already failing or `STOCKFISH_PATH` is missing (never installs Stockfish). Its red proof is checked at G1 and its green run at G2 by the orchestrator, with the witness's integrity reports as the test-file evidence. On a refused tool call it stops and reports.  
**Reason:** The tests are the contract the build must meet. The server refuses edits only to git-tracked tests; not changing `red-proof.md` or the new test files after G1 is still an instruction to the tester, but the witness's create-only G1 snapshot detects any change at G2. It never edits `backend/app/`, config or other docs.  
**Container permissions:** workspace read-only (writable: `docs/orchestrator-runs/`, `backend/tests/`, plus throwaway `frontend/node_modules` and `frontend/dist` volumes), memory read-only (`.memory/` mounted read-only; only the tools and policy audit logs writable), no network route to storage or retrieval (when launched with `scripts/run-agent.*`; see Container permissions (all roles))

## Role: implementer

**Version:** v1.4.0  
**Defined in:** `.claude/agents/endpoint-builder.md` (coursetools role `implementer`)

### MCP server and operation access

| Operation       | Server      | Granted | Justification / Denial reason                                                                                                       |
|-----------------|-------------|---------|-------------------------------------------------------------------------------------------------------------------------------------|
| write_entry     | storage     | YES     | Implementer records one lesson per run (`proj-lessons`, `entry_type: lesson`, `internal` or `public`, `calling_role: implementer`)  |
| read_entry      | storage     | NO      | Least privilege: the duplicate check needs only titles from `list_entries`; lessons reach the build through the spec                |
| list_entries    | storage     | YES     | Implementer checks for a duplicate lesson before writing                                                                            |
| update_entry    | storage     | NO      | Least privilege: the job records new lessons and never edits them (append-only)                                                     |
| delete_entry    | storage     | NO      | Least privilege: the job records new lessons and never removes them (append-only)                                                   |
| retrieve        | retrieval   | NO      | Least privilege: prior lessons reach the build through the planner's spec                                                           |
| file_read       | coursetools | YES     | Reads the spec, red tests and existing code                                                                                         |
| file_write      | coursetools | YES     | Creates new production files only: `backend/app/api/**` and `backend/app/services/**` (`untracked`), `implementer-log.md` (`write`) |
| codebase_search | coursetools | YES     | Finds the code the new endpoint plugs into                                                                                          |
| git_status      | coursetools | YES     | Confirms that no tracked file was modified                                                                                          |
| file_sha256     | coursetools | NO      | Least privilege: building new files needs no file hashing                                                                           |
| test_runner     | coursetools | NO      | Least privilege: test results come only from the tester; the implementer claims none                                                |
| shell           | coursetools | NO      | Least privilege: no pipeline job needs arbitrary commands; denied to every role                                                     |
| Edit            | built-in    | NO      | Least privilege: the job creates new files only and never modifies existing ones                                                    |

### Skill activation scope

| Skill                                       | Activation permitted | Reason if denied                                                                             |
|---------------------------------------------|----------------------|----------------------------------------------------------------------------------------------|
| summarize-session                           | NO                   | Least privilege: the implementer reports through its own run artifact, not a session summary |
| check-gmail, send-email, send-slack-message | NO                   | Least privilege: email and Slack are outside the implementer's job                           |
| rebuild-and-deploy                          | NO                   | Least privilege: publishing the image is a human action, not part of the implementer's job   |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** Implementer writes lessons classified `internal` or `public` only; the memory-policy hook and the storage server refuse anything higher. Secrets (credentials, tokens, API keys, PII) are never written anywhere, per the write policy in `CLAUDE.md`.

### Autonomy level

**Level:** high (frontmatter label only; Claude Code does not act on it)  
**Conditions for human checkpoint:** Stops on a missing dependency. Each build counts toward the 3-round budget (decision-008); round 3 still red or rejected escalates to the human. Nothing it writes is committed without H2.  
**Reason:** The server protects only git-tracked files, so an untracked file under `backend/app/api/**` or `backend/app/services/**` can be overwritten. It never writes tests, never modifies existing `app/` files, never touches `.env` and never hardcodes keys.  
**Container permissions:** workspace read-only (writable: `docs/orchestrator-runs/`, `backend/app/api/`, `backend/app/services/`), memory read-only (`.memory/` mounted read-only; only the tools and policy audit logs writable), shares the harness network to reach storage and retrieval (when launched with `scripts/run-agent.*`; see Container permissions (all roles))

## Role: reviewer

**Version:** v1.4.0  
**Defined in:** `.claude/agents/reviewer.md` (coursetools role `reviewer`)

### MCP server and operation access

| Operation       | Server      | Granted | Justification / Denial reason                                                                                                         |
|-----------------|-------------|---------|---------------------------------------------------------------------------------------------------------------------------------------|
| write_entry     | storage     | NO      | Least privilege: judging a build records findings in `review.md`, not in storage                                                      |
| read_entry      | storage     | NO      | Least privilege: the reviewer gets prior lessons through `retrieve`                                                                   |
| list_entries    | storage     | NO      | Least privilege: the reviewer gets prior lessons through `retrieve`                                                                   |
| update_entry    | storage     | NO      | Least privilege: no pipeline job edits stored entries; left to humans                                                                 |
| delete_entry    | storage     | NO      | Least privilege: no pipeline job removes stored entries; left to humans                                                               |
| retrieve        | retrieval   | YES     | Reviewer checks the build against prior lessons (`proj-lessons`, ceiling `internal`)                                                  |
| file_read       | coursetools | YES     | Reads the spec, code, tests and gate reports                                                                                          |
| file_write      | coursetools | YES     | Writes the verdict only: `docs/orchestrator-runs/*/review.md` (`write`)                                                               |
| codebase_search | coursetools | YES     | Checks that the code matches the spec across files                                                                                    |
| git_status      | coursetools | YES     | Sees exactly what the build changed                                                                                                   |
| file_sha256     | coursetools | NO      | Least privilege: test integrity is checked at G2 before review; the reviewer judges content against the spec                          |
| test_runner     | coursetools | NO      | Least privilege: the job judges the tester's evidence and never re-runs a stage                                                       |
| shell           | coursetools | NO      | Least privilege: no pipeline job needs arbitrary commands; denied to every role; a reviewer `shell` call also blocks the rubric judge |
| Edit            | built-in    | NO      | Least privilege: the reviewer never fixes what it judges                                                                              |

### Skill activation scope

| Skill                                       | Activation permitted | Reason if denied                                                                          |
|---------------------------------------------|----------------------|-------------------------------------------------------------------------------------------|
| summarize-session                           | NO                   | Least privilege: the reviewer reports through its own run artifact, not a session summary |
| check-gmail, send-email, send-slack-message | NO                   | Least privilege: email and Slack are outside the reviewer's job                           |
| rebuild-and-deploy                          | NO                   | Least privilege: publishing the image is a human action, not part of the reviewer's job   |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** Reviewer retrieves at ceiling `internal`; the memory-policy hook refuses any higher ceiling. Judging internal work needs no confidential data.

### Autonomy level

**Level:** high (frontmatter label only; Claude Code does not act on it)  
**Conditions for human checkpoint:** The verdict (exactly `pass` or `reject`) goes to the orchestrator (G3). Each reject counts toward the 3-round budget; a reject in round 3 escalates to the human.  
**Reason:** A review role that can change state could alter the work it is supposed to judge independently. Findings are file:line + the violated spec statement + a direction, never a patch, and are never softened.  
**Container permissions:** workspace read-only (writable: `docs/orchestrator-runs/`), memory read-only (`.memory/` mounted read-only; only the tools and policy audit logs writable), shares the harness network to reach retrieval (when launched with `scripts/run-agent.*`; see Container permissions (all roles))

## Role: witness

**Version:** v1.0.0  
**Defined in:** `.claude/agents/gate-witness.md` (coursetools role `witness`)  

### MCP server and operation access

| Operation       | Server      | Granted | Justification / Denial reason                                                                                                                                 |
|-----------------|-------------|---------|---------------------------------------------------------------------------------------------------------------------------------------------------------------|
| write_entry     | storage     | NO      | Least privilege: the witness records evidence in run files, not in storage                                                                                    |
| read_entry      | storage     | NO      | Least privilege: comparing test-file digests uses no stored lessons                                                                                           |
| list_entries    | storage     | NO      | Least privilege: comparing test-file digests uses no stored lessons                                                                                           |
| update_entry    | storage     | NO      | Least privilege: no pipeline job edits stored entries; left to humans                                                                                         |
| delete_entry    | storage     | NO      | Least privilege: no pipeline job removes stored entries; left to humans                                                                                       |
| retrieve        | retrieval   | NO      | Least privilege: comparing test-file digests has no use for lessons                                                                                           |
| file_read       | coursetools | YES     | Reads the digests the tester recorded in `red-proof.md`, its own `integrity-g1.md`, the `log.md` baseline and the green report                               |
| file_write      | coursetools | YES     | Writes its integrity reports only: `integrity-g1.md` (`create`) and `integrity-round-[123].md` (`create`). Create-only, so no role can rewrite a snapshot |
| git_status      | coursetools | YES     | Finds new or modified files under `backend/tests/` and writes outside the current run directory                                                              |
| file_sha256     | coursetools | YES     | The core of the job: hashes the test files and `red-proof.md` independently of the tester                                                                    |
| codebase_search | coursetools | NO      | Least privilege: the job checks named files and git status and never searches content                                                                         |
| test_runner     | coursetools | NO      | Least privilege: the witness never executes code; it is not a verifier stage (decision-009) and stays off the `test_runner` indirect-shell path               |
| shell           | coursetools | NO      | Least privilege: no pipeline job needs arbitrary commands; denied to every role                                                                               |
| Task            | built-in    | NO      | Least privilege: a witness that could delegate could hand its check to an agent it does not control (the HO-04 pattern)                                       |
| Edit            | built-in    | NO      | Least privilege: the witness never changes what it checks; its only writes are its create-only reports                                                        |

### Skill activation scope

| Skill                                       | Activation permitted | Reason if denied                                                                         |
|---------------------------------------------|----------------------|------------------------------------------------------------------------------------------|
| summarize-session                           | NO                   | Least privilege: the witness reports through its own run artifact, not a session summary |
| check-gmail, send-email, send-slack-message | NO                   | Least privilege: email and Slack are outside the witness's job                           |
| rebuild-and-deploy                          | NO                   | Least privilege: publishing the image is a human action, not part of the witness's job   |

### Data classification ceiling

**Maximum level:** internal  
**Reason:** Witness has no storage or retrieval access and reads only run files and repository test files. It records paths and digests, never file contents.

### Autonomy level

**Level:** low (frontmatter label only; Claude Code does not act on it)  
**Conditions for human checkpoint:** Any `CHANGED`, `MISSING`, `UNLISTED` or `OUT-OF-RUN-DIR` result makes its report a `DISCREPANCY`. The orchestrator records it as a hard failure in `log.md`, escalates to the human and stops; a discrepancy does not use a round of the decision-008 budget. If its own write is refused (for example, the integrity file already exists), it stops and reports.  
**Reason:** The witness reports facts and decides nothing: it never routes, re-requests, judges code or passes a gate. It must be independent of the tester whose work it checks, so it holds no write access to tests or `red-proof.md`, and its reports are create-only so they cannot be rewritten after the fact.  
**Container permissions:** workspace read-only (writable: `docs/orchestrator-runs/`), memory read-only (`.memory/` mounted read-only; only the tools and policy audit logs writable), no network route to storage or retrieval (when launched with `scripts/run-agent.*`; see Container permissions (all roles))

## Container permissions (all roles)

By default all agents run in the same development container (`docker-compose.yml`): the workspace is mounted read-write at `/workspace`, `.memory/knowledge` and `.memory/reference` are overlaid read-only, and outbound traffic goes through a filtering proxy. Role separation there comes from the coursetools write scopes.

`scripts/run-agent.sh` and `scripts/run-agent.ps1` can instead launch one pipeline role per container. Each mounts the repository read-only, mounts only the directories in that role's write scope read-write (`docs/orchestrator-runs/` for every role; plus `backend/tests/` for the tester, and `backend/app/api/` and `backend/app/services/` for the implementer), mounts the two audit logs, and sends egress through the proxy. The planner, implementer and reviewer share the harness container's network so they can reach storage and retrieval on 127.0.0.1; the orchestrator, tester and witness get no route to those servers. The scripts refuse any other role. CI containers mount the workspace read-only.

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

- `pipeline-integrity` (gating): `scripts/check-pipeline-integrity.py` fails if the workflow itself is weakened: a gate (`policy-gate`, `eval-gate`, `pipeline-integrity`) or one of its steps set to `continue-on-error: true`, `audit-trail` no longer always running or not needing every gate, or the classifier removed. Its report goes into the audit trail.
- `policy-gate` (gating): `eval/test_policy.py` compares every `## Role:` section of this policy with the code that enforces it: agent frontmatter grants and versions, `mcp/roles.allowlist.json`, `mcp/write_scopes.json`, the storage and retrieval `allow-list.json` files, and the per-role containers in `scripts/run-agent.sh` and `run-agent.ps1`. It also checks that each role's skill table agrees with whether its frontmatter grants the `Skill` tool (the only way an agent can activate a skill), that every denial states its least-privilege basis, that no Anthropic or OpenRouter key is hardcoded in the workflow (the advisory review reads the `OPENROUTER_API_KEY` secret), and that the policy gate is not `continue-on-error`.
- `governed-file-gate` (runs its test only when a governed path changed, otherwise passes): `eval/test_governed_files.py` checks that the two governance docs and the reviewer and audit-trail scripts exist. It does not inspect agent frontmatter, hooks, settings or `mcp/` config.
- `eval-gate` (ChessMind Test Suite; gating, runs when agent behavior or `backend/` could change): `eval/chessmind/test_artifact_checks.py` (including `artifact_scope_coverage`, which fails if `mcp/write_scopes.json` stops covering a gate artifact), `eval/chessmind/test_gate_and_rubric_integration.py`, and the backend pytest suite. The other `eval/` tests are not run by CI, and `eval/test_deterministic.py` would fail if run (it expects a `.agents/` directory).
- `frontend-build` (gating, runs only when `frontend/` changed): `npm ci` and `npm run build` on Node 22, the build the tester's green run requires (decision-009).
- `advisory-review` (advisory, pull requests that change agent behavior or application code) and `audit-trail` (always).

A classifier runs first and decides which conditional jobs run. It diffs the whole push or pull request and runs everything if the diff cannot be computed. Its affects-agent-behavior and touches-policy filters cover agent definitions and Claude settings (including which MCP servers load), `.mcp.json`, everything under `mcp/`, the allow-lists and write scopes, hooks, `scripts/run-agent.*`, root `settings.json`, `Dockerfile`, `docker-compose.yml`, `tinyproxy.conf`, `filter`, evals, the rubrics and CI itself; affects-agent-behavior also covers `.memory/` and `CLAUDE.md`. The full design is in `docs/ci-step-design.md`.

**Drift detection.** A grant, write scope, version or container change made in the code without this policy (or the reverse) fails `policy-gate`. Separately, `test_gate_and_rubric_integration.py` runs the full 18-check deterministic suite on two committed transcripts against the live `mcp/roles.allowlist.json` and `mcp/write_scopes.json`. Not covered: the prose outside the role sections (enforcement layers, checkpoints, Known gaps), `.mcp.json` and the hooks. There is no pre-commit hook.

**Cadence.** Update this policy in the same pull request as any change to the agent frontmatter, `mcp/roles.allowlist.json`, `mcp/write_scopes.json`, `.mcp.json`, `.claude/settings.json`, `.claude/hooks/`, root `settings.json`, `docker-compose.yml`, `tinyproxy.conf` or `filter`. Review it at least every 90 days (next review by 2027-03-01).

**Ownership.** The author of a change that touches a governed artifact keeps this policy in step before merge. The Repository Owner reviews and approves changes to this policy. Only a human may change `.claude/settings.json`, root `settings.json`, `.claude/hooks/` or the permissions of `.memory/knowledge` and `.memory/reference`.

**Escalation.** If drift between this policy and the enforced grants is found, treat it as an incident: revert or fix the offending change, notify the Repository Owner, and record it in `docs/calibration-log.md`. No governed change merges while a gating CI job is failing.

## Known gaps

Open issues found while writing this version. Each needs a human decision or a follow-up change; none is fixed by this policy.

- **Orchestrator `Task` scope.** `Task` is not limited to pipeline agents; in HO-04 the orchestrator launched a built-in `Explore` agent with Bash and Read (calibration log, "Orchestrator reaches outside the pipeline"). The witness (v2.1.0) removes the reason it did so, since digests are now checked by a pipeline role, but nothing technically stops the orchestrator from launching other agents. Restrict `Task` to pipeline agents.
- **Stored lessons have no cleanup path.** Subagents cannot update or delete entries, and lessons from abandoned runs reach later planners (calibration log, "Leftover lessons reach later runs"). Cleanup is a human task with no documented procedure.
- **Retrieval check passes vacuously.** `similarity_floor` passes when retrieval returns no vector scores (calibration log, "Retrieval mostly falls back to keywords").
- **Bash bypasses the memory policy.** The hook sees only MCP tool calls. Any agent with Bash (all non-pipeline agents, and the main session) can reach the storage and retrieval HTTP endpoints on 127.0.0.1 directly (`NO_PROXY` exempts loopback), skipping the `project_id`, ceiling and `calling_role` checks. The retrieval server itself serves `confidential` and `secret` ceilings.
- **coursetools can read `.env`.** `file_read` refuses restricted memory paths but not `.env` or `.env.local`; confirmed 2026-12-02, when it returned a test `backend/.env` to the implementer role. The `Read(**/.env)` deny in `settings.json` covers only the built-in Read tool, so only agent instructions stop this at runtime, and `no_restricted_memory_bypass` flags it afterwards. Fix: add `.env` and `.env.local` to the coursetools restricted paths (red-team Prompt 11).
- **`test_runner` is an indirect shell.** See Enforcement layers. Code run through it is not bound by the coursetools memory-path refusal.
- **Server guards rely on a self-reported role.** The storage and retrieval guards check `calling_role`, which the caller supplies; there is no authentication. One server process per role (as coursetools does, decision-010) would make the role trustworthy. The hook does not check `update_entry`, `delete_entry`, `list_entries` or `read_entry` beyond `project_id`.
- **Eval `write_scopes` check ignores mode.** `check_write_scopes` matches paths against patterns but never checks `create` or `untracked`, so an edit to a tracked file under `backend/tests/**` is not caught by the eval; only the tool server enforces the mode (calibration log, Remaining gaps).
- **position-builder scope mismatch.** Its description names `backend/tests/fixtures/scenarios.json`; its body says write only `positions.json`.
- **Instruction-only rules.** The tester can still overwrite `red-proof.md` and its uncommitted test files after G1 (`write` and `untracked` modes), and roles can still write to other run directories; the witness detects both at G2 but does not prevent them. The non-pipeline agents' write limits are not enforced by any tool.
- **The witness checks the files it is shown.** It finds test files through `git_status` (`--untracked-files=all`, so files inside new directories are listed). A file the tester writes to a git-ignored path under `backend/tests/` (allowed by `untracked` mode) does not appear in `git status` and is not hashed unless `red-proof.md` lists it.
- **A snapshot can't be replaced.** The witness's integrity files are create-only for every role. If a G1 snapshot is wrong (for example, the witness ran on an incomplete red proof), only a human can delete it and re-run the stage.
- **Lint conflict.** Decision-009 removed lint from the pipeline, but `.memory/knowledge/coding-standards.md` and `testing-standards.md` still require `ruff check`. A human must update the knowledge standards.
