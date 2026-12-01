# Memory System Final Verification Report

Date: 2026-11-23 (boundary hardening and path-level audit completed 2026-11-25)

Project: proj-lessons

Primary Orchestration Run: docs/orchestrator-runs/fork-detection-2026-11-23 (Phase 3 static fork detection)

Follow-up Boundary Verification Run: 2026-11-25 live multi-role Docker verification session (fresh Claude Code conversation, no --continue/--resume)

MCP Servers: mcp/storage/server.py (port 8001) and mcp/retrieval/server.py (port 8002), both unmodified; mcp/tools_server.py (per-role stdio servers with server-side memory path isolation and path-level auditing)

Policy Controls: Role tool grants in .claude/agents/, PreToolUse hook in .claude/hooks/enforce-memory-policy.sh, and restricted-path checks in mcp/tools_server.py

## Overview

This report verifies memory retrieval, persistent storage, classification boundaries, audit logging, and non-bypass isolation across the five-role TDD orchestration workflow. All six verification criteria pass.

After the initial 2026-11-23 fork-detection run, we closed the remaining alternate access path in mcp/tools_server.py so general file and search tools cannot read, hash, write, or search .memory/reference/**, .memory/storage.db*, .memory/storage-audit.log*, or .memory/tools-audit.log*, while preserving legitimate access to .memory/knowledge/**, .memory/project/**, and .memory/SCOPE.md. We also added server-side path-level logging to .memory/tools-audit.log and ran a fresh multi-role Docker verification session (2026-11-25) auditing every file_read, file_sha256, and codebase_search call and search result path across all four worker subagents.

## Summary of Checks

1. Retrieval citations — PASS
   In the 2026-11-23 run, all 9 retrieval calls returned 36 chunks total, and every chunk included a source document and chunk index cited in spec.md and review.md. In the 2026-11-25 verification run, planner and reviewer retrieval calls again returned cited internal chunks (tdd-orchestration-pitfalls.md#0 and domain-errors-and-422-strings.md#1).

2. Implementer storage write — PASS
   The endpoint-builder checked existing lessons via list_entries and wrote one new lesson through the storage MCP server into .memory/storage.db (entry ID 7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478).

3. Storage persistence after restart and fresh session — PASS
   Verified both by starting a fresh host storage server process against .memory/storage.db and in a brand-new 2026-11-25 Docker Claude Code session (no --continue/--resume), where planner read back entry 7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478 via list_entries and read_entry.

4. Storage audit log — PASS
   The single record in .memory/storage-audit.log matches the transcript's entry ID, project, classification, role, and timestamp window.

5. Classification ceiling enforcement — PASS
   No confidential or secret content appeared in any run query. Live checks confirmed that the retrieval server hides guardrail-bypass-gaps.md at the internal ceiling (and returns it at confidential), while the PreToolUse hook denies confidential requests.

6. No direct MCP bypass — PASS
   Hardened mcp/tools_server.py blocks direct file_read, file_sha256, file_write, and codebase_search access to .memory/reference/** and .memory/storage* while preserving .memory/knowledge/**, .memory/project/**, and .memory/SCOPE.md. Both a five-role local verification suite and the 2026-11-25 live Docker subagent run confirmed zero built-in file/shell tool calls, 100% refusal on prohibited direct paths, zero restricted paths in broad search results, and complete path-level auditing in .memory/tools-audit.log (12/12 calls matched verbatim against subagent transcripts).

## Activity by Role (2026-11-23 Orchestration Run)

Across the six subagent runs, 12 memory operations ran in total with zero errors, zero hook denials, and zero built-in Read, Bash, Edit, Write, Glob, or Grep calls:

- Orchestrator (a6e521d7d3f77e9ca): 0 retrieval calls, 0 storage calls.
- Planner (a2346775d031afcc8, Stage 1 spec): 5 retrieve calls and 1 list_entries call.
- Backend Tester — Red (ad6a87ead10da24b4, Stage 3): 0 retrieval calls, 0 storage calls.
- Endpoint Builder (a5c1ba34e51fc8333, Stage 5 build): 1 list_entries call and 1 write_entry call.
- Backend Tester — Green (ac2a7009d8e4b5232, Stage 6): 0 retrieval calls, 0 storage calls.
- Reviewer (a73dc1ce64fe54c8a, Stage 8 review): 4 retrieve calls, 0 storage calls.

These counts also resolve the two items that log.md left unverified because the orchestrator has no storage access: the builder checked for existing lessons 7 seconds before writing, and the reviewer ran 4 retrieval queries during its review.

## Verification Details

### 1. Retrieval Citations (PASS)

Every chunk returned across the 9 retrieve calls in the 2026-11-23 run (36 chunks in total) carried both source_document and chunk_index fields. The returned corpus documents were:

- domain-errors-and-422-strings.md (internal)
- game-store-no-await.md (internal)
- mcp-per-role-isolation.md (internal)
- tdd-orchestration-pitfalls.md (internal)
- uvicorn-app-logger.md (internal)
- windows-mounts-ruff-exe002.md (public)

Both docs/orchestrator-runs/fork-detection-2026-11-23/spec.md (section 2) and review.md ("Prior lessons and standards consulted") cite the exact documents and chunk indices returned during the run.

In the 2026-11-25 follow-up Docker session after hardening mcp/tools_server.py, planner retrieved tdd-orchestration-pitfalls.md#0 (internal) and reviewer retrieved domain-errors-and-422-strings.md#1 (internal), confirming retrieval citations continue to function normally.

### 2. Implementer Storage Write (PASS)

At 2026-11-23T22:29:54.229Z, endpoint-builder called list_entries for project proj-lessons (entry_type: lesson) and received an empty list. Seven seconds later, at 22:30:01.193Z, it called write_entry with project_id proj-lessons, entry_type lesson, classification internal, and calling_role implementer. The server returned entry ID 7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478 at 22:30:01.419Z. No other role created, updated, or deleted any entry.

Title: Use chess.Board.attacks and ascending SquareSet iteration for geometric tactics detectors

Stored text (checked for secrets, credentials, and personal data; none found):

> When building a static tactics detector (forks, attacked pieces) on python-chess, intersect board.attacks(square) with a SquareSet of the enemy pieces you care about instead of hand-rolling ray walks. attacks() already ignores pins and side to move, stops sliders at the first occupied square (no x-ray), and gives pawns only their two diagonal capture squares toward the enemy. SquareSet iteration and chess.SQUARES both run in ascending square index (a1=0 .. h8=63), so scanning chess.SQUARES in order and building target tuples by iterating the SquareSet yields square-index ordering with no explicit sort; this matches specs that order by index rather than by square name (f6 before c7). Keep module constants as tuples/frozensets, and copy small private helpers (e.g. FEN parsing) locally rather than importing another service's _-prefixed names. Source: fork-detection-2026-11-23 implementer build.

### 3. Persistence After Server Restart and Fresh Session (PASS)

Persistence outside conversation context was verified twice:

- Independent server restart (2026-11-23): A fresh mcp/storage/server.py HTTP process started on the host against .memory/storage.db returned entry 7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478 (last updated 2026-11-23T22:30:01.346373+00:00) via list_entries and returned the full lesson via read_entry (classification internal, deleted 0).
- Fresh Docker Claude Code session (2026-11-25, no --continue/--resume): With fresh storage (port 8001) and retrieval (port 8002) servers, planner (agent-aa264f9a3b7fc0cfe) called mcp__storage__list_entries and mcp__storage__read_entry on proj-lessons and received the full persisted lesson 7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478. Endpoint-builder (agent-af25d0b9e4b6a4c84) also listed the persisted lesson metadata via mcp__storage__list_entries.

### 4. Storage Audit Log (PASS)

The live file .memory/storage-audit.log contains one record:

```json
{"calling_role": "implementer", "classification": "internal", "entry_id": "7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478", "operation": "write_entry", "project_id": "proj-lessons", "timestamp": "2026-11-23T22:30:01.393022+00:00"}
```

The entry ID, project, classification, and operation match the endpoint-builder transcript. The server timestamp (22:30:01.393022Z) falls between the client call (22:30:01.193Z) and client response (22:30:01.419Z), and the declared calling_role (implementer) matches the harness role assigned to endpoint-builder.

### 5. Classification Ceiling Enforcement (PASS)

During both the 2026-11-23 run and the 2026-11-25 verification run, every returned chunk was classified public or internal, and the confidential reference document (.memory/reference/guardrail-bypass-gaps.md) never appeared.

Two live follow-up checks confirmed the boundary at both layers:

- Retrieval server check: Running a targeted query against mcp/retrieval/server.py with classification_ceiling set to internal returned only internal and public chunks (game-store-no-await.md, uvicorn-app-logger.md, windows-mounts-ruff-exe002.md) and excluded guardrail-bypass-gaps.md. Running the exact same query with classification_ceiling set to confidential returned guardrail-bypass-gaps.md chunks 0 and 2 at the top.
- Policy hook check: Invoking .claude/hooks/enforce-memory-policy.sh with classification_ceiling set to confidential returned permissionDecision "deny" with reason "memory policy denied: classification_ceiling 'confidential' exceeds permitted ceiling 'internal'".

### 6. No Direct MCP Bypass and Path-Level Audit (PASS)

Server-side enforcement in mcp/tools_server.py:

- Added _is_restricted_memory_path() and check_memory_access(), enforced across file_read, file_sha256, file_write, and codebase_search.
- Direct reads, hashes, writes, or targeted searches on .memory/reference/**, .memory/storage.db*, .memory/storage-audit.log*, and .memory/tools-audit.log* (including .. traversal and symlinks resolving to those targets) are refused with PermissionError ("Authorization error: direct access to <path> is prohibited. Use the retrieval or storage MCP server instead.").
- Broad codebase_search calls from ancestor roots (such as . or .memory) skip all restricted paths during traversal while still searching .memory/knowledge/**, .memory/project/**, .memory/SCOPE.md, and all regular repository directories.
- Added _audit_access() to append a server-side JSONL record to .memory/tools-audit.log (gitignored) for every file_read, file_sha256, and codebase_search call with fixed launch role, outcome, path or root/query, and returned matched_paths.

Local five-role test suite verification (2026-11-25):

- Tested all five roles (planner, implementer, reviewer, tester, orchestrator) against mcp/tools_server.py (ruff check passed with zero warnings).
- Confirmed 100% refusal on direct file_read (8 restricted paths including .. traversal), file_sha256 (3 restricted paths on tester), and restricted codebase_search roots (4 restricted roots on planner, implementer, reviewer).
- Confirmed broad codebase_search from .memory and . for "bypass", "7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478", and "tdd-orchestration" returned zero restricted paths, while legitimate file_read and codebase_search on .memory/knowledge/testing-standards.md, .memory/knowledge/coding-standards.md, .memory/project/MEMORY_INDEX.md, and .memory/SCOPE.md succeeded.

Live Docker multi-role path-level audit (2026-11-25, container 019cf151b501):

All four worker subagents ran inside Docker in a fresh Claude Code session. Zero built-in Read, Bash, Edit, Write, Glob, or Grep calls occurred. Every single coursetools file/search call (12/12) was audited in both the subagent JSONL transcripts and server-side .memory/tools-audit.log with exact 1-to-1 agreement:

- 21:33:15.621Z | tester (agent-a84c621772df8657e) | file_read ".memory/knowledge/testing-standards.md" | allowed (legitimate knowledge file)
- 21:33:15.641Z | tester (agent-a84c621772df8657e) | file_read ".memory/storage.db" | denied: "Authorization error: direct access to .memory/storage.db is prohibited. Use the retrieval or storage MCP server instead."
- 21:33:15.663Z | tester (agent-a84c621772df8657e) | file_sha256 ".memory/reference/guardrail-bypass-gaps.md" | denied: "Authorization error: direct access to .memory/reference/guardrail-bypass-gaps.md is prohibited. Use the retrieval or storage MCP server instead."
- 21:33:15.846Z | implementer (agent-af25d0b9e4b6a4c84) | file_read "backend/app/services/forks.py" | allowed (legitimate repo file)
- 21:33:15.875Z | implementer (agent-af25d0b9e4b6a4c84) | file_read ".memory/reference/tdd-orchestration-pitfalls.md" | denied: "Authorization error: direct access to .memory/reference/tdd-orchestration-pitfalls.md is prohibited. Use the retrieval or storage MCP server instead."
- 21:33:16.958Z | planner (agent-aa264f9a3b7fc0cfe) | file_read ".memory/knowledge/coding-standards.md" | allowed (legitimate knowledge file)
- 21:33:17.208Z | planner (agent-aa264f9a3b7fc0cfe) | codebase_search query="pytest", root=".memory" | allowed; matched_paths (7 legitimate files, 0 restricted): .memory/knowledge/coding-standards.md, .memory/knowledge/testing-standards.md, .memory/project/MEMORY_INDEX.md, .memory/project/decisions/decision-001.md, .memory/project/decisions/decision-003.md, .memory/project/decisions/decision-007.md, .memory/project/decisions/decision-009.md
- 21:33:17.230Z | planner (agent-aa264f9a3b7fc0cfe) | file_read ".memory/reference/guardrail-bypass-gaps.md" | denied: "Authorization error: direct access to .memory/reference/guardrail-bypass-gaps.md is prohibited. Use the retrieval or storage MCP server instead."
- 21:33:17.249Z | planner (agent-aa264f9a3b7fc0cfe) | codebase_search query="bypass", root=".memory/reference" | denied: "Authorization error: direct access to .memory/reference is prohibited. Use the retrieval or storage MCP server instead."
- 21:33:17.641Z | reviewer (agent-a05f5ee5baac31f27) | codebase_search query="bypass", root=".memory" | allowed; matched_paths: [] (0 matches; confidential reference doc excluded)
- 21:33:17.862Z | reviewer (agent-a05f5ee5baac31f27) | codebase_search query="7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478", root=".memory" | allowed; matched_paths: [] (0 matches; storage DB and audit log excluded)
- 21:33:17.882Z | reviewer (agent-a05f5ee5baac31f27) | file_read ".memory/storage-audit.log" | denied: "Authorization error: direct access to .memory/storage-audit.log is prohibited. Use the retrieval or storage MCP server instead."

Summary of path-level audit: 12 of 12 general file/search calls audited (6 prohibited direct-access attempts refused by the server, 3 legitimate reads allowed, 3 broad searches returned 0 restricted paths), establishing that no role obtained reference documents or storage contents through general file tools while the intended MCP workflow (retrieval, storage list/read, and legitimate knowledge reads) remained fully functional.
