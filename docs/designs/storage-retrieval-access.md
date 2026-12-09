# Storage and Retrieval Access Review (TDD Orchestration)

> **Update 2026-12-02 (decision-012):** both servers now load an `allow-list.json` and check the caller's `calling_role` on every tool. Where this design says the servers are unmodified, read that as describing the design before decision-012.

**Date:** 2026-11-23 (updated 2026-11-25)  
**Project scope:** proj-lessons  
**Servers reviewed:** `mcp/retrieval/server.py` (`retrieval`, HTTP port 8002), `mcp/storage/server.py` (`storage`, HTTP port 8001) — both left unmodified — and `mcp/tools_server.py` (`coursetools_*`, stdio per role)  
**Workflow reference:** `docs/chessmind-routing-and-tool-grant-map.md`

## Design Principles

- **Least privilege:** Only grant a server or operation when a role cannot fulfill its bounded responsibility without it. Roles that do not need retrieval or storage receive neither.
- **No destructive storage access for subagents:** No subagent is granted `update_entry` or `delete_entry`. Stored lessons are append-only for subagents; updates and soft-deletes stay human-only.
- **Hard internal ceiling:** Every role with retrieval or storage access is capped at internal (permitted: public, internal; denied: confidential, secret).
- **Config- and server-enforced, not prompt-only:** Tool availability is enforced through each agent's `tools` and `disallowedTools` frontmatter in `.claude/agents/*.md`; classification ceilings, project scoping, and `calling_role` attribution are enforced via `.claude/settings.json` (`PreToolUse` hook `.claude/hooks/enforce-memory-policy.sh`) and the storage server's built-in write validation; and direct bypass via general file tools is blocked in `mcp/tools_server.py`.

## Role-by-Role Access Matrix

### 1. Orchestrator (`orchestrator.md`)
- **Retrieval operations:** None
- **Storage operations:** None
- **Classification ceiling:** None (N/A)
- **Justification:** The orchestrator only sequences stages, checks gates (G1, G2, G3), and records run status in `log.md`. It delegates using file paths and never writes specs, code, or technical reviews, so it has no need for retrieval or storage access.

### 2. Planner (`planner.md`)
- **Assigned responsibility:** Retrieve permitted prior lessons before deciding how the coding work should proceed.
- **Retrieval operations:** `retrieve` (`mcp__retrieval__retrieve`)
- **Storage operations:** `list_entries`, `read_entry` (`mcp__storage__list_entries`, `mcp__storage__read_entry`)
- **Classification ceiling:** internal
- **Justification:** Before writing `spec.md`, the planner needs to check both committed reference lessons (`retrieval`) and recent runtime lessons recorded by earlier builds (`storage`) so the spec accounts for known pitfalls and conventions. Read-only access is sufficient; the planner has no reason to write, edit, or delete storage entries.

### 3. Tester (`backend-tester.md`)
- **Retrieval operations:** None
- **Storage operations:** None
- **Classification ceiling:** None (N/A)
- **Justification:** The tester writes tests strictly from the approved `spec.md` and `.memory/knowledge/testing-standards.md` (already read via `file_read`), proves them red, and verifies green runs. Keeping it off both servers preserves strict isolation between test authoring and prior implementation notes.

### 4. Implementer (`endpoint-builder.md`)
- **Assigned responsibility:** Record a new lesson learned during the coding work.
- **Retrieval operations:** None
- **Storage operations:** `list_entries`, `write_entry` (`mcp__storage__list_entries`, `mcp__storage__write_entry`)
- **Classification ceiling:** internal (writes accepted only at public or internal; confidential and secret rejected)
- **Justification:** The implementer builds to the approved `spec.md`, which already incorporates prior lessons gathered by the planner, so it does not need retrieval access. Granting `write_entry` allows it to record practical lessons discovered during implementation (scoped to proj-lessons, entry_type = lesson, calling_role = implementer), while metadata-only `list_entries` lets it avoid recording duplicate titles without exposing full content or allowing edits/deletes.

### 5. Reviewer (`reviewer.md`)
- **Assigned responsibility:** Retrieve relevant standards or prior lessons while evaluating the completed build and tests.
- **Retrieval operations:** `retrieve` (`mcp__retrieval__retrieve`)
- **Storage operations:** None
- **Classification ceiling:** internal
- **Justification:** While judging production code and tests against `spec.md`, the reviewer uses read-only `retrieve` to check established proj-lessons lessons and spot recurring failure modes (such as async store races, error-formatting mismatches, or logging traps). It does not need storage read or write access.

## Enforcement Through Role and System Configuration

Both `mcp/retrieval/server.py` and `mcp/storage/server.py` remain unmodified. Access rules, classification ceilings, and non-bypass boundaries are enforced through four layers:

1. **Server registration (`.mcp.json` and `.claude/settings.local.json`):**
   - Registers the unmodified HTTP MCP servers `storage` (`http://127.0.0.1:8001/mcp`) and `retrieval` (`http://127.0.0.1:8002/mcp`) alongside the six `coursetools_*` stdio servers (the sixth, `coursetools_witness`, was added by decision-013).
2. **Role tool restrictions (`.claude/agents/*.md`):**
   - Each agent's `tools` list exposes only its exact permitted retrieval/storage operations.
   - Every ungranted retrieval and storage tool is explicitly blocked in `disallowedTools` (Orchestrator, Tester and Witness block all six tools; Reviewer blocks all five storage tools; Implementer blocks `retrieve`, `read_entry`, `update_entry`, and `delete_entry`; Planner blocks `write_entry`, `update_entry`, and `delete_entry`).
3. **System policy hook (`.claude/settings.json` + `.claude/hooks/enforce-memory-policy.sh`) and server validation:**
   - A `PreToolUse` hook matching `^mcp__(retrieval|storage)__` intercepts every retrieval and storage call before execution:
     - Denies any call whose `project_id` is not `proj-lessons`.
     - Denies any `mcp__retrieval__retrieve` call whose `classification_ceiling` is above internal (so no subagent can request `confidential` or `secret`).
     - Denies any `mcp__storage__write_entry` call whose `classification` is above internal or whose `calling_role` is empty or `unknown`.
   - In addition, `mcp/storage/server.py` rejects `confidential` and `secret` writes at the server layer and writes an append-only audit trail to `storage-audit.log`.
4. **Non-bypass path isolation and path-level auditing (`mcp/tools_server.py`):**
   - `check_memory_access()` in `mcp/tools_server.py` refuses direct `file_read`, `file_sha256`, `file_write`, and `codebase_search` (when targeting a restricted root) on `.memory/reference/**`, `.memory/storage.db*`, `.memory/storage-audit.log*`, and `.memory/tools-audit.log*`, and skips those paths (including symlinks resolving to them) during broad `codebase_search` traversals.
   - Legitimate reads and searches on `.memory/knowledge/**` (such as `testing-standards.md` and `coding-standards.md`), `.memory/project/**`, and `.memory/SCOPE.md` remain permitted.
   - Every `file_read`, `file_sha256`, and `codebase_search` call (including outcome, path/root/query, and `matched_paths`) is appended server-side to `.memory/tools-audit.log` (gitignored) with the fixed launch role (`COURSETOOLS_ROLE`) so future runs automatically produce a complete path-level audit trail.
