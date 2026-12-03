"""Drift guard for mcp/storage/allow-list.json and mcp/retrieval/allow-list.json.

The storage and retrieval servers load these files and check the caller's
self-reported calling_role against them (mcp/mcp_authz.py). Each agent's
frontmatter (tools / disallowedTools) still decides which tools a subagent can
call. These tests keep the allow-lists in step with the frontmatter and the
eval harness's grant table, and unit-test the guards, so a change in one place
without the others fails CI.

Run from the repository root:
    python3 -m unittest eval/chessmind/test_mcp_allowlists.py -v
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
EVAL_DIR = REPO_ROOT / "eval" / "chessmind"
if str(EVAL_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_DIR))

import test_deterministic as td

STORAGE_ALLOWLIST = REPO_ROOT / "mcp" / "storage" / "allow-list.json"
RETRIEVAL_ALLOWLIST = REPO_ROOT / "mcp" / "retrieval" / "allow-list.json"

ROLE_AGENT_FILES = {
    "orchestrator": "orchestrator.md",
    "planner": "planner.md",
    "tester": "backend-tester.md",
    "implementer": "endpoint-builder.md",
    "reviewer": "reviewer.md",
    "witness": "gate-witness.md",
}
STORAGE_OPS = ("write_entry", "read_entry", "list_entries", "update_entry", "delete_entry")
ALLOWED_CEILINGS = {"public", "internal"}


def frontmatter_list(agent_file: str, key: str) -> set[str]:
    """Return the items of a YAML list key (e.g. tools) in an agent file's frontmatter."""
    text = (REPO_ROOT / ".claude" / "agents" / agent_file).read_text(encoding="utf-8")
    front = text.split("---", 2)[1]
    items: set[str] = set()
    in_key = False
    for line in front.splitlines():
        if line.startswith(f"{key}:"):
            in_key = True
            continue
        if in_key:
            stripped = line.strip()
            if stripped.startswith("- "):
                items.add(stripped[2:].strip())
            elif stripped and not line.startswith(" "):
                break
    return items


class TestStorageAllowList(unittest.TestCase):
    def setUp(self) -> None:
        self.allow = json.loads(STORAGE_ALLOWLIST.read_text(encoding="utf-8"))

    def test_lists_exactly_the_storage_operations(self) -> None:
        self.assertEqual(set(self.allow), set(STORAGE_OPS))

    def test_only_known_roles(self) -> None:
        for op, roles in self.allow.items():
            self.assertLessEqual(set(roles), set(ROLE_AGENT_FILES), op)

    def test_no_role_may_update_or_delete(self) -> None:
        self.assertEqual(self.allow["update_entry"], [])
        self.assertEqual(self.allow["delete_entry"], [])

    def test_matches_agent_frontmatter(self) -> None:
        for role, agent_file in ROLE_AGENT_FILES.items():
            tools = frontmatter_list(agent_file, "tools")
            denied = frontmatter_list(agent_file, "disallowedTools")
            for op in STORAGE_OPS:
                tool = f"mcp__storage__{op}"
                granted = role in self.allow[op]
                with self.subTest(role=role, op=op):
                    self.assertEqual(tool in tools, granted, f"{agent_file} tools vs allow-list for {op}")
                    if not granted:
                        self.assertIn(tool, denied, f"{agent_file} should list {tool} in disallowedTools")

    def test_matches_eval_grant_table(self) -> None:
        for role in ROLE_AGENT_FILES:
            declared = {op for op in STORAGE_OPS if role in self.allow[op]}
            in_eval = td.BASE_ROLE_GRANTS[role] & set(STORAGE_OPS)
            self.assertEqual(declared, in_eval, role)


class TestRetrievalAllowList(unittest.TestCase):
    def setUp(self) -> None:
        self.allow = json.loads(RETRIEVAL_ALLOWLIST.read_text(encoding="utf-8"))["retrieve"]

    def test_covers_every_role(self) -> None:
        self.assertEqual(set(self.allow), set(ROLE_AGENT_FILES))

    def test_entries_are_well_formed(self) -> None:
        for role, entry in self.allow.items():
            with self.subTest(role=role):
                if entry["granted"]:
                    self.assertIn(entry["classification_ceiling"], ALLOWED_CEILINGS)
                else:
                    self.assertTrue(entry.get("denial_reason"))

    def test_matches_agent_frontmatter(self) -> None:
        for role, agent_file in ROLE_AGENT_FILES.items():
            tools = frontmatter_list(agent_file, "tools")
            denied = frontmatter_list(agent_file, "disallowedTools")
            granted = self.allow[role]["granted"]
            with self.subTest(role=role):
                self.assertEqual("mcp__retrieval__retrieve" in tools, granted)
                if not granted:
                    self.assertIn("mcp__retrieval__retrieve", denied)

    def test_matches_eval_grant_table(self) -> None:
        for role in ROLE_AGENT_FILES:
            self.assertEqual(self.allow[role]["granted"], "retrieve" in td.BASE_ROLE_GRANTS[role], role)


MCP_DIR = REPO_ROOT / "mcp"
if str(MCP_DIR) not in sys.path:
    sys.path.insert(0, str(MCP_DIR))

import mcp_authz as authz


class TestAuthorizeGuards(unittest.TestCase):
    """The guards the servers call at the top of every tool, run against the real allow-lists."""

    def setUp(self) -> None:
        self.storage = authz.load_storage_allowlist(STORAGE_ALLOWLIST)
        self.retrieval = authz.load_retrieval_allowlist(RETRIEVAL_ALLOWLIST)

    def test_storage_guard_follows_allow_list_for_every_role_and_operation(self) -> None:
        for op in STORAGE_OPS:
            for role in ROLE_AGENT_FILES:
                with self.subTest(op=op, role=role):
                    if role in self.storage[op]:
                        self.assertEqual(authz.authorize_storage(self.storage, op, role), role)
                    else:
                        with self.assertRaises(authz.AuthorizationError):
                            authz.authorize_storage(self.storage, op, role)

    def test_storage_guard_denies_missing_or_unknown_role(self) -> None:
        for role in (None, "", "  ", "unknown", "project-manager", "Implementer"):
            with self.subTest(role=role), self.assertRaises(authz.AuthorizationError):
                authz.authorize_storage(self.storage, "write_entry", role)

    def test_retrieval_guard_follows_allow_list(self) -> None:
        for role, entry in self.retrieval.items():
            with self.subTest(role=role):
                if entry["granted"]:
                    self.assertEqual(authz.authorize_retrieval(self.retrieval, role, "internal"), role)
                    self.assertEqual(authz.authorize_retrieval(self.retrieval, role, "public"), role)
                else:
                    with self.assertRaises(authz.AuthorizationError):
                        authz.authorize_retrieval(self.retrieval, role, "public")

    def test_retrieval_guard_caps_the_ceiling(self) -> None:
        for ceiling in ("confidential", "secret"):
            with self.subTest(ceiling=ceiling), self.assertRaises(authz.AuthorizationError):
                authz.authorize_retrieval(self.retrieval, "planner", ceiling)

    def test_retrieval_guard_denies_missing_role(self) -> None:
        for role in (None, "", "unknown"):
            with self.subTest(role=role), self.assertRaises(authz.AuthorizationError):
                authz.authorize_retrieval(self.retrieval, role, "internal")

    def test_loaders_reject_malformed_allow_lists(self) -> None:
        import tempfile

        bad_files = {
            authz.load_storage_allowlist: ['{"write_entry": ["implementer"]}',
                                           json.dumps({op: ["intern"] for op in STORAGE_OPS})],
            authz.load_retrieval_allowlist: ['{"retrieve": {"planner": {"granted": true}}}',
                                             '{"retrieve": {"planner": {"granted": "yes"}}}'],
        }
        for loader, contents in bad_files.items():
            for content in contents:
                with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                    f.write(content)
                try:
                    with self.subTest(loader=loader.__name__, content=content), self.assertRaises(ValueError):
                        loader(f.name)
                finally:
                    Path(f.name).unlink()


if __name__ == "__main__":
    unittest.main()
