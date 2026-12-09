# Decision 012 - Storage and retrieval tools check calling_role against allow-list.json

**Date:** 2026-12-02
**Review by:** 2027-03-02
**Status:** Active. User-requested 2026-12-02 ("add an authorize guard to each mcp tool in the storage and retrieval servers"); design chosen by the agent.

**Decision:**
- `mcp/storage/allow-list.json` and `mcp/retrieval/allow-list.json` declare the
  governance policy's per-role grants. Both servers load their file at startup
  and refuse to start if it is missing or malformed.
- Every storage tool (`write_entry`, `read_entry`, `list_entries`,
  `update_entry`, `delete_entry`) and `retrieve` calls a guard in
  `mcp/mcp_authz.py` first. `read_entry`, `list_entries` and `retrieve` gained a
  `calling_role` parameter; a missing or unlisted role is refused. `retrieve` is
  also refused above the role's `classification_ceiling`.
- Storage refusals go to the storage audit log as `denied_operation` records
  (not `operation`, so the eval never counts them as performed). Retrieval now
  has its own audit log, `.memory/retrieval-audit.log`, recording allowed and
  denied calls.
- Planner, reviewer and endpoint-builder pass `calling_role` on every storage
  and retrieval call.

**Why (things you can't tell from the code):**
- Reverses the earlier "servers left unmodified" design in
  `docs/designs/storage-retrieval-access.md`, at the user's request.
- The role is self-reported. Claude Code does not tell an MCP server which
  subagent is calling (the same limit decision-010 hit), so the guard stops
  unidentified and mistaken calls and caps the ceiling, but cannot stop a caller
  that claims another role. Agent frontmatter stays the primary control.
- Denials use a separate key because `eval/chessmind/test_deterministic.py`
  counts audit records with `operation` as performed writes.

**Limits:** Anything that can reach 127.0.0.1:8001/8002 directly (Bash, the main
session) can still claim any role.

**Alternatives rejected:** One storage/retrieval process per role, like
coursetools in decision-010. That makes the role trustworthy but means renaming
every storage/retrieval tool in agent frontmatter, the hook matcher, the eval and
`.mcp.json`; left as the follow-up if a trustworthy role is needed.
