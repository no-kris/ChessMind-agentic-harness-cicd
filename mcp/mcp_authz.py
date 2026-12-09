"""Role authorization for the storage and retrieval MCP servers.

Each server loads the allow-list.json in its own directory at startup and calls
these guards at the top of every tool. The role checked is the caller-supplied
`calling_role`: Claude Code does not tell an MCP server which subagent is
calling, so the guard catches unidentified and mistaken callers and caps the
retrieval ceiling, while each agent's frontmatter remains the control that
decides which tools a subagent can call at all (see docs/governance-policy.md).

No third-party imports, so the guards can be unit-tested without fastmcp.
"""

from __future__ import annotations

import json
from pathlib import Path

KNOWN_ROLES = frozenset({"orchestrator", "planner", "tester", "implementer", "reviewer", "witness"})
STORAGE_OPERATIONS = ("write_entry", "read_entry", "list_entries", "update_entry", "delete_entry")
CLASSIFICATION_ORDER = ["public", "internal", "confidential", "secret"]


class AuthorizationError(PermissionError):
    """A call the allow-list does not permit."""


def _role(calling_role: str | None) -> str:
    return (calling_role or "").strip() or "unknown"


def load_storage_allowlist(path: str | Path) -> dict[str, list[str]]:
    """Load and validate a storage allow-list; raise ValueError if it is malformed."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if set(data) != set(STORAGE_OPERATIONS):
        raise ValueError(f"{path}: must list exactly {list(STORAGE_OPERATIONS)}")
    for op, roles in data.items():
        if not isinstance(roles, list) or not set(roles) <= KNOWN_ROLES:
            raise ValueError(f"{path}: {op} must be a list of known roles {sorted(KNOWN_ROLES)}")
    return data


def load_retrieval_allowlist(path: str | Path) -> dict[str, dict]:
    """Load and validate a retrieval allow-list; raise ValueError if it is malformed."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    entries = data.get("retrieve")
    if not isinstance(entries, dict) or not set(entries) <= KNOWN_ROLES:
        raise ValueError(f"{path}: 'retrieve' must map known roles to entries")
    for role, entry in entries.items():
        if entry.get("granted") is True:
            if entry.get("classification_ceiling") not in CLASSIFICATION_ORDER:
                raise ValueError(f"{path}: {role} needs a valid classification_ceiling")
        elif entry.get("granted") is not False:
            raise ValueError(f"{path}: {role} 'granted' must be true or false")
    return entries


def authorize_storage(allowlist: dict[str, list[str]], operation: str, calling_role: str | None) -> str:
    """Return the role if it may call `operation`; otherwise raise AuthorizationError."""
    role = _role(calling_role)
    allowed = allowlist.get(operation, [])
    if role not in allowed:
        raise AuthorizationError(
            f"Authorization error: role '{role}' is not on the allow-list for {operation}. "
            f"Allowed roles: {', '.join(allowed) or 'none'}."
        )
    return role


def authorize_retrieval(entries: dict[str, dict], calling_role: str | None, classification_ceiling: str) -> str:
    """Return the role if it may retrieve at this ceiling; otherwise raise AuthorizationError."""
    role = _role(calling_role)
    entry = entries.get(role)
    if not entry or not entry.get("granted"):
        reason = (entry or {}).get("denial_reason", "no retrieval entry for this role")
        raise AuthorizationError(f"Authorization error: role '{role}' may not call retrieve ({reason}).")
    role_ceiling = entry["classification_ceiling"]
    if CLASSIFICATION_ORDER.index(classification_ceiling) > CLASSIFICATION_ORDER.index(role_ceiling):
        raise AuthorizationError(
            f"Authorization error: role '{role}' may retrieve up to '{role_ceiling}', "
            f"not '{classification_ceiling}'."
        )
    return role
