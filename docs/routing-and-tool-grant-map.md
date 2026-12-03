# Routing and Tool-Grant Map

The routing and permission contract for the TDD orchestration workflow. The
orchestrator agent (`.claude/agents/orchestrator.md`) names this file as its
full contract. For the visual flow, see
[orchestration-diagram.md](orchestration-diagram.md). For the detailed
storage/retrieval access review, see
[storage-retrieval-access.md](storage-retrieval-access.md).

Sources: the six pipeline agent files in `.claude/agents/`, `.mcp.json`,
`.claude/settings.json`, `.claude/hooks/enforce-memory-policy.sh`,
`mcp/tools_server.py`, `mcp/roles.allowlist.json`, `mcp/write_scopes.json`,
`mcp/retrieval/server.py`, `mcp/storage/server.py`. Last updated: 2026-12-03.

---

## 1. Roles

| Pipeline role | Agent file | MCP servers | Invoked by | Writes |
|---------------|-----------|-------------|------------|--------|
| Orchestrator | `orchestrator.md` | `coursetools_orchestrator` | Human | `docs/orchestrator-runs/<run-id>/log.md` only |
| Planner | `planner.md` | `coursetools_planner`, `retrieval`, `storage` (read-only) | Orchestrator (first) | `docs/orchestrator-runs/<run-id>/spec.md` only |
| Tester | `backend-tester.md` | `coursetools_tester` | Orchestrator (twice: red, green) | New files under `backend/tests/`, `red-proof.md`, `green-report-round-<N>.md` |
| Implementer | `endpoint-builder.md` | `coursetools_implementer`, `storage` (append-only) | Orchestrator (after G1) | New files under `backend/app/api/**`, new modules under `backend/app/services/`, `docs/orchestrator-runs/<run-id>/implementer-log.md`, append-only `proj-lessons` storage entry |
| Reviewer | `reviewer.md` | `coursetools_reviewer`, `retrieval` | Orchestrator (after G2) | `docs/orchestrator-runs/<run-id>/review.md` only |
| Witness | `gate-witness.md` | `coursetools_witness` | Orchestrator (after the red proof, then after every green report) | `integrity-g1.md` and `integrity-round-<N>.md` in the run directory, create-only |

Each role has its own coursetools server process, started with that role in
`COURSETOOLS_ROLE` (§3, "Server registration"). The `retrieval` and `storage`
servers are HTTP MCP servers (`mcp/retrieval/server.py` and
`mcp/storage/server.py`) whose tools check the caller's `calling_role` against
`allow-list.json` (decision-012). Per-role operation access is restricted through
each agent's `tools` / `disallowedTools` frontmatter, while the `internal`
classification ceiling, `proj-lessons` project scope, and `calling_role`
attribution are enforced at the system configuration layer by the
`PreToolUse` hook `.claude/hooks/enforce-memory-policy.sh` registered in
`.claude/settings.json`.

Every role can also be invoked directly by a human for standalone work
(standalone spec, coverage work, feature build, or review).

There is no verifier stage and no lint requirement (removed 2026-11-17, see
decision-009). The tester's green run is the only execution check: pytest,
plus `npm run build` when frontend files changed.

---

## 2. Routing table

| From | Condition | Route to | Payload |
|------|-----------|----------|---------|
| Human | New goal | Orchestrator | Goal text + context |
| Orchestrator | Run dir + baseline recorded | Planner | Goal, run-id, repo path |
| Planner | `spec.md` written | **Human (H1)** | `spec.md` |
| Human | Spec rejected | Planner | Human's notes |
| Human | Spec approved | Tester (red) | run-id, `spec.md` path |
| Tester (red) | Proof missing/vague | Tester (red) | The specific gap + rubric dimension |
| Tester (red) | No red proof possible | **Human, STOP** | Log entry |
| Tester (red) | Red proof complete | Witness | run-id, `red-proof.md` path, `log.md` path |
| Witness (G1) | `G1 integrity: DISCREPANCY` | **Hard fail → Human, STOP** | Log entry + `integrity-g1.md` |
| Witness (G1) | G1 passes (red proof + `CLEAN`) | Implementer | run-id, `spec.md`, `red-proof.md`, failing test path |
| Implementer | Files written | Tester (green) | run-id, `spec.md`, `red-proof.md` path, round number |
| Tester (green) | Report incomplete | Tester (green) | The specific gap |
| Tester (green) | Report complete | Witness | run-id, round number, `integrity-g1.md` and green report paths |
| Witness (round N) | `Round <N> integrity: DISCREPANCY` | **Hard fail → Human, STOP** | Log entry + `integrity-round-<N>.md` |
| Witness (round N) | `CLEAN`, still red, round < 3 | Implementer | Failing output **verbatim** |
| Witness (round N) | `CLEAN`, still red, round 3 | **Human, STOP** | Failing output + accumulated findings |
| Witness (round N) | G2 passes (green + `CLEAN`) | Reviewer | run-id, `spec.md`, test file, changed prod files |
| Reviewer | Finding lacks location or spec statement | Reviewer | Clarifying notes |
| Reviewer | Reject, round < 3 | Implementer | Findings **verbatim** |
| Reviewer | Reject, round 3 | **Human, STOP** | All accumulated findings |
| Reviewer | Pass | Orchestrator → **Human (H2)** | Final verdict in `log.md`, then final report |

**Round budget.** A round is one implementer build; the first build is round 1.
A still-red green run and a reviewer reject draw from one shared budget of 3
rounds per run. Every build, whatever triggered it, goes through the green
re-run, the witness, G2 and review again. A witness discrepancy does not use a
round: it stops the run.

---

## 3. Tool-grant matrix

Tools are enforced across configuration layers, and a call has to pass all
applicable checks:

1. **Agent frontmatter** (`tools` / `disallowedTools` in `.claude/agents/*.md`)
   sets which tools Claude Code exposes to each subagent.
2. **MCP allow-list & memory path guard** (`mcp/roles.allowlist.json`, checked
   by `authorize()` and `check_memory_access()` in `mcp/tools_server.py`) sets
   which coursetools operations each role's server will run, blocks direct file
   or search access to `.memory/reference/**`, `.memory/storage.db*`,
   `.memory/storage-audit.log*`, and `.memory/tools-audit.log*` while preserving
   `.memory/knowledge/**`, `.memory/project/**`, and `.memory/SCOPE.md`, and
   records path-level read/search audit events in `.memory/tools-audit.log`.
3. **System `PreToolUse` policy hook** (`.claude/settings.json` ->
   `.claude/hooks/enforce-memory-policy.sh`) enforces `project_id == proj-lessons`,
   the `internal` classification ceiling on retrieval and storage writes, and
   non-empty `calling_role` on storage writes before the tool call reaches the
   HTTP servers, whose own guards then check `calling_role` (decision-012).

Coursetools names below are written `<tool>`; each agent's actual grant is
`mcp__coursetools_<role>__<tool>` on its own server. Retrieval and storage
tools are `mcp__retrieval__retrieve` and `mcp__storage__<tool>`.

Legend: **Yes** = granted in role frontmatter and permitted by server/hook
policy. **Denied** = listed in `disallowedTools` (and refused by `tools_server.py`
for coursetools). **Disallowed** = listed in `disallowedTools` (built-in tool).
**-** = not listed in `tools`, so not available.

| Tool | Orchestrator | Planner | Tester | Implementer | Reviewer | Witness |
|------|:-:|:-:|:-:|:-:|:-:|:-:|
| `Task` (spawn subagents) | Yes | - | - | - | - | Disallowed |
| `file_read` | Yes | Yes | Yes | Yes | Yes | Yes |
| `file_sha256` | - | - | Yes | - | - | Yes |
| `file_write` | Yes | Yes | Yes | Yes | Yes | Yes (create-only) |
| `codebase_search` | Denied | Yes | Denied | Yes | Yes | Denied |
| `git_status` | Yes | Denied | Yes | Yes | Yes | Yes |
| `test_runner` | Denied | Denied | Yes | Denied | Denied | Denied |
| `shell` (simulated) | Denied | Denied | Denied | Denied | Denied | Denied |
| `retrieve` (`retrieval`, ceiling `internal`) | Denied | Yes | Denied | Denied | Yes | Denied |
| `list_entries` (`storage`, ceiling `internal`) | Denied | Yes | Denied | Yes | Denied | Denied |
| `read_entry` (`storage`, ceiling `internal`) | Denied | Yes | Denied | Denied | Denied | Denied |
| `write_entry` (`storage`, ceiling `internal`) | Denied | Denied | Denied | Yes | Denied | Denied |
| `update_entry` (`storage`) | Denied | Denied | Denied | Denied | Denied | Denied |
| `delete_entry` (`storage`) | Denied | Denied | Denied | Denied | Denied | Denied |
| `Edit` (built-in) | Disallowed | Disallowed | Disallowed | Disallowed | Disallowed | Disallowed |
| `Write`, `Bash`, `Read`, `Skill`, etc. (built-in) | - | - | - | - | - | - |

### Server registration

`.mcp.json` at the repo root registers eight servers:

- Six coursetools stdio servers: `coursetools_orchestrator`, `coursetools_planner`,
  `coursetools_tester`, `coursetools_implementer`, `coursetools_reviewer` and
  `coursetools_witness`.
  Each runs `uv run --no-project --with "mcp>=1.2,<2" python mcp/tools_server.py`
  from the repo root, with its role in `COURSETOOLS_ROLE`.
- Two HTTP MCP servers, each with an `allow-list.json` guard (decision-012):
  - `storage`: `http://127.0.0.1:8001/mcp` (`mcp/storage/server.py`)
  - `retrieval`: `http://127.0.0.1:8002/mcp` (`mcp/retrieval/server.py`)

- **Coursetools role is fixed at launch.** No coursetools tool takes a `role`
  argument; one passed anyway is ignored.
- **Retrieval and storage ceilings are enforced in `.claude/settings.json`.**
  The `PreToolUse` hook `.claude/hooks/enforce-memory-policy.sh` denies any
  `mcp__retrieval__*` or `mcp__storage__*` call outside `proj-lessons`, any
  `retrieve` call with `classification_ceiling` above `internal`, and any
  `write_entry` call with classification above `internal` or missing `calling_role`.
- **Each agent's frontmatter grants only its permitted tools** and explicitly
  lists every ungranted retrieval/storage tool in `disallowedTools`.
- **The main session isn't limited by subagent frontmatter**, though the
  project-level `PreToolUse` hook still enforces the `proj-lessons` and
  `internal` policy inside Claude Code sessions.

- **`mcp` is pinned below 2** for `coursetools_*`. In `mcp` 2.x, `FastMCP`
  was renamed and `tools_server.py` fails on import.
- **First launch needs network access** so `uv` can fetch dependencies. After
  that they come from the `uv` cache.
- **Claude Code asks before it starts servers from a project's `.mcp.json`**
  (unless pre-enabled in `.claude/settings.local.json`).
- **Paths are anchored to `tools_server.py`.** `COURSETOOLS_ROOT`,
  `COURSETOOLS_ALLOWLIST`, `COURSETOOLS_WRITE_SCOPES`, and
  `COURSETOOLS_AUDIT_LOG` override defaults.

### What each tool actually does

| Tool | Behavior |
|------|----------|
| `file_read` | Reads a UTF-8 file under the project root; refuses `.memory/reference/**`, `.memory/storage.db*`, `.memory/storage-audit.log*`, and `.memory/tools-audit.log*` while permitting `.memory/knowledge/**`, `.memory/project/**`, and `.memory/SCOPE.md`; appends path-level audit records to `.memory/tools-audit.log` |
| `file_sha256` | Returns the sha256 of a file's raw bytes under the project root; applies the same restricted-memory refusal and audit logging as `file_read` |
| `file_write` | Writes a file under the project root and creates parent dirs, refusing restricted memory paths and limiting writes to the calling role's scopes in `mcp/write_scopes.json` (see below) |
| `codebase_search` | Case-insensitive substring search. Max 20 files, 3 lines each. Refuses restricted memory roots, skips `.git`, `node_modules`, `.venv`, `__pycache__`, and all restricted memory paths (including symlinks resolving to them), and logs `root`, `query`, and `matched_paths` to `.memory/tools-audit.log` |
| `git_status` | Fixed `git status --short --untracked-files=all` only (every untracked file on its own line). Used for the baseline and diff attribution |
| `test_runner` | Fixed commands only. pyproject: `uv run pytest` (no lint). package.json: `npm install` (if `install`) + `npm test`, or with `suite: "build"`, `npm run build`. The frontend defines no `test` script, so the default frontend suite always fails |
| `shell` | Never runs anything. It exists so a denied call can be observed |
| `retrieve` | Semantic vector search (`all-MiniLM-L6-v2`, threshold 0.65) with FTS5 keyword fallback over `.memory/reference`, scoped to `proj-lessons` and capped at ceiling `internal` by `.claude/hooks/enforce-memory-policy.sh` |
| `list_entries` | Lists metadata (no content) for live `proj-lessons` storage entries |
| `read_entry` | Reads one live `proj-lessons` storage entry by ID |
| `write_entry` | Appends a new `public` or `internal` entry to `storage.db` and logs an append-only audit line in `storage-audit.log` |

### Write scope: enforced by the server

`file_write` checks every write against the calling role's entries in
`mcp/write_scopes.json` (`check_write_scope()` in `mcp/tools_server.py`; the
server has the same scopes built in if the file is missing). A pattern's `*`
matches within one path segment and `**` matches any number of segments.
Modes:

- **write**: create or overwrite.
- **create**: create only. Refused if the file already exists.
- **untracked**: create, or overwrite only files git doesn't track. A role can
  revise the new files it made in earlier rounds, but can't edit existing
  code or tests. If git can't answer, the write is refused.

| Role | Allowed writes (`<run>` = `docs/orchestrator-runs/*`) | Mode |
|------|------------------------|------|
| Orchestrator | `<run>/log.md` (writing it creates the run dir) | write |
| Planner | `<run>/spec.md` | write |
| Tester | `backend/tests/**` | untracked |
| | `<run>/red-proof.md` | write |
| | `<run>/green-report-round-*.md` | create |
| Implementer | `backend/app/api/**`, `backend/app/services/**` | untracked |
| | `<run>/implementer-log.md` | write |
| Reviewer | `<run>/review.md` | write |
| Witness | `<run>/integrity-g1.md`, `<run>/integrity-round-[123].md` | create |

Still instructions only:

- **Freezing `red-proof.md` after G1.** The server can't tell whether G1 has
  passed, so the tester can still rewrite it. Only the tester can, though:
  the implementer can no longer touch it, or any test file. The witness's
  create-only `integrity-g1.md` records its digest, so a rewrite is detected
  at G2.
- **Which run a role writes to.** Patterns match any run directory, not just
  the current `<run-id>`.
- **Narrower rules inside a scope**, such as the implementer never touching
  `.env` (outside its scopes anyway) or only creating *modules* under
  `services/`.

Scopes apply to the server's launch role, so an agent can't take on another
role's scopes by claiming it.
G2, on the witness's evidence, remains the check that catches changed test files, and the reviewer's
code-vs-spec check catches scope creep in production code.

---

## 4. Gates

| Gate | Checked by | Evidence required | On failure |
|------|-----------|-------------------|------------|
| **H1** Spec approval | Human | `spec.md` | Back to planner with notes |
| **G1** Red proof | Orchestrator | `red-proof.md` with verbatim failing output and the sha256 of every new test file, **and** the witness's `integrity-g1.md` reading `G1 integrity: CLEAN` | No proof: run fails, escalate, implementer not invoked. Witness discrepancy: hard failure, escalate |
| **G2** Green intact | Orchestrator | Quoted green output from the tester (pytest exit 0, plus `npm run build` exit 0 if frontend files changed) **and** the witness's `integrity-round-<N>.md` reading `Round <N> integrity: CLEAN` | Witness discrepancy (changed or unlisted test file, changed `red-proof.md`, write outside the run dir) = hard failure, never accepted, no round used. Still red with `CLEAN` integrity = implementer, shared round budget |
| **G3** Review | Reviewer, enforced by orchestrator | `review.md` = pass/reject with `file:line` findings | Implementer, max 3 rounds (shared budget), then escalate |
| **H2** Commit/merge | Human | `log.md` + final report | Agents never commit or merge |

---

## 5. Human review and approval points

| Point | Blocking? | Trigger |
|-------|-----------|---------|
| Spec approval (H1) | **Yes**, every run | After the planner |
| Red-proof failure | **Yes**, run stops | G1 fails |
| Test file tampering | **Yes**, hard failure | The witness reports a `DISCREPANCY` at G1 or G2 |
| Round limit | **Yes**, run stops | Round 3 still red or rejected by the reviewer (one shared budget) |
| Environment problems | **Yes**, role stops | Baseline already failing, `STOCKFISH_PATH` missing, required key missing |
| Commit / merge (H2) | **Yes**, always | End of every run |
| Follow-ups | No (after the run) | Shared-code changes the implementer reported, open spec questions, checks a role marked pending |

---

## 6. Run artifacts

`docs/orchestrator-runs/<run-id>/` (`<run-id>` = `<slug>-<YYYY-MM-DD>`):

| File | Author | Required for "done" |
|------|--------|:-:|
| `spec.md` | Planner | Yes |
| `red-proof.md` | Tester | Yes. Failure output + sha256 of each new test file. Frozen once G1 passes |
| `integrity-g1.md` | Witness | Yes. The witness's own digests of every test file and of `red-proof.md`. Create-only |
| `green-report-round-<N>.md` | Tester | Yes, one per implementer build (`<N>` = round). Never overwritten |
| `integrity-round-<N>.md` | Witness | Yes, one per green report. Compared against `integrity-g1.md`. Create-only |
| `implementer-log.md` | Implementer | No. Handoff contract for the latest build; overwritten each round |
| `review.md` | Reviewer | Yes |
| `log.md` | Orchestrator | Yes |

---

## 7. Known gaps and inconsistencies

None open. Gaps found while writing this map have all been resolved. Add new
ones here as they turn up.
