"""Sample deterministic harness checks for the full workflow."""

from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_governance_policy_mentions_least_privilege():
    text = (REPO / "docs" / "governance-policy.md").read_text(encoding="utf-8")
    assert "Every role starts with no access" in text


def test_all_required_directories_exist():
    for relative in [".agents", ".skills", "mcp-servers/storage", "mcp-servers/retrieval", "docs/adr"]:
        assert (REPO / relative).exists()
