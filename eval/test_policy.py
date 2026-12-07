"""Policy test suite: docs/governance-policy.md must match what ChessMind enforces.

Run by the CI policy-gate job. Besides the workflow checks at the end, each
"## Role:" section of the policy is compared with the code that enforces it:

- agent frontmatter (`tools` / `disallowedTools`, `version`) in .claude/agents/
- the coursetools allow-list and write scopes (mcp/roles.allowlist.json,
  mcp/write_scopes.json)
- the storage and retrieval allow-lists (mcp/storage/allow-list.json,
  mcp/retrieval/allow-list.json)
- the per-role containers in scripts/run-agent.sh and scripts/run-agent.ps1

A grant changed in one place without the policy (or the reverse) fails here.
Standard library only, so it runs in any container.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POLICY = ROOT / "docs" / "governance-policy.md"

# Pipeline role -> agent file (coursetools role names differ from three file names).
ROLE_AGENT_FILES = {
    "orchestrator": "orchestrator.md",
    "planner": "planner.md",
    "tester": "backend-tester.md",
    "implementer": "endpoint-builder.md",
    "reviewer": "reviewer.md",
    "witness": "gate-witness.md",
}
ROLE_SUBSECTIONS = (
    "### MCP server and operation access",
    "### Skill activation scope",
    "### Data classification ceiling",
    "### Autonomy level",
)
CLASSIFICATION_ORDER = ["public", "internal", "confidential", "secret"]


# ---------------------------------------------------------------------------
# Parsing helpers
# ---------------------------------------------------------------------------


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def role_sections() -> dict[str, str]:
    """Map each '## Role: <name>' heading in the policy to its section text."""
    sections: dict[str, str] = {}
    for part in re.split(r"(?m)^(?=## )", read(POLICY)):
        match = re.match(r"## Role: (\S+)", part)
        if match:
            sections[match.group(1)] = part
    return sections


def table_after(section: str, heading: str) -> list[list[str]]:
    """Return the data rows of the first Markdown table after `heading`."""
    lines = section.split(heading, 1)[1].splitlines()
    rows: list[list[str]] = []
    started = False
    for line in lines:
        if line.startswith("|"):
            started = True
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
        elif started:
            break
    return [row for row in rows[2:]]  # drop header and separator


def field(section: str, name: str) -> str:
    match = re.search(rf"^\*\*{re.escape(name)}:\*\*\s*(.+?)\s*$", section, flags=re.M)
    assert match, f"missing **{name}:** line"
    return match.group(1)


def frontmatter(agent_file: str) -> tuple[dict[str, str], dict[str, set[str]]]:
    """Return (scalar keys, list keys) from an agent file's YAML frontmatter."""
    front = read(ROOT / ".claude" / "agents" / agent_file).split("---", 2)[1]
    scalars: dict[str, str] = {}
    lists: dict[str, set[str]] = {}
    current = None
    for line in front.splitlines():
        if re.match(r"^[A-Za-z]\w*:", line):
            key, _, value = line.partition(":")
            current = key
            if value.strip():
                scalars[key] = value.strip()
            else:
                lists[key] = set()
        elif current in lists and line.strip().startswith("- "):
            lists[current].add(line.strip()[2:].strip())
    return scalars, lists


def tool_name(role: str, operation: str, server: str) -> str:
    """The Claude Code tool name a policy row refers to."""
    return {
        "storage": f"mcp__storage__{operation}",
        "retrieval": f"mcp__retrieval__{operation}",
        "coursetools": f"mcp__coursetools_{role}__{operation}",
        "built-in": operation,
    }[server]


def access_rows(role: str) -> list[tuple[str, str, bool, str]]:
    rows = table_after(role_sections()[role], "### MCP server and operation access")
    return [(op, server, granted == "YES", reason) for op, server, granted, reason in rows]


def run_agent_sh_roles() -> dict[str, tuple[set[str], bool]]:
    """Role -> (write dirs, reaches storage/retrieval) from scripts/run-agent.sh."""
    block = re.search(r'case "\$ROLE" in\n(.*?)\nesac', read(ROOT / "scripts" / "run-agent.sh"), flags=re.S).group(1)
    roles = {}
    for name, body in re.findall(r"^  (\w+)\)\n(.*?);;", block, flags=re.S | re.M):
        dirs = re.search(r"WRITE_DIRS=\(\s*(.*?)\s*\)", body).group(1).split()
        roles[name] = (set(dirs), "MEMORY_SERVERS=1" in body)
    return roles


def run_agent_ps1_roles() -> dict[str, tuple[set[str], bool]]:
    """Role -> (write dirs, reaches storage/retrieval) from scripts/run-agent.ps1."""
    text = read(ROOT / "scripts" / "run-agent.ps1")
    block = text.split("switch ($RoleName) {", 1)[1]
    roles = {}
    for name, body in re.findall(r"^    '(\w+)' \{\n(.*?)^    \}", block, flags=re.S | re.M):
        dirs = re.findall(r"'([^']+)'", re.search(r"\$WriteDirs = @\((.*?)\)", body).group(1))
        roles[name] = (set(dirs), "$MemoryServers = $true" in body)
    return roles


# ---------------------------------------------------------------------------
# Role sections: structure
# ---------------------------------------------------------------------------


def test_policy_has_one_section_per_pipeline_role():
    assert set(role_sections()) == set(ROLE_AGENT_FILES), (
        "docs/governance-policy.md must have exactly one '## Role:' section per pipeline role"
    )


def test_every_role_section_has_the_required_parts():
    for role, section in role_sections().items():
        for heading in ROLE_SUBSECTIONS:
            assert heading in section, f"{role}: missing '{heading}'"
        for name in ("Version", "Defined in", "Maximum level", "Level",
                     "Conditions for human checkpoint", "Container permissions"):
            field(section, name)


def test_versions_and_agent_files_match():
    for role, agent_file in ROLE_AGENT_FILES.items():
        section = role_sections()[role]
        assert f"`.claude/agents/{agent_file}`" in field(section, "Defined in"), role
        scalars, _ = frontmatter(agent_file)
        assert field(section, "Version") == f"v{scalars['version']}", (
            f"{role}: policy version {field(section, 'Version')} != {agent_file} version {scalars['version']}"
        )


# ---------------------------------------------------------------------------
# Role sections: grants
# ---------------------------------------------------------------------------


def test_access_table_matches_agent_frontmatter():
    for role, agent_file in ROLE_AGENT_FILES.items():
        _, lists = frontmatter(agent_file)
        tools = lists.get("tools", set())
        for op, server, granted, _ in access_rows(role):
            name = tool_name(role, op, server)
            if granted:
                assert name in tools, f"{role}: policy grants {name} but {agent_file} `tools` does not list it"
            else:
                # `tools` is the allow-list: a tool it does not list is unavailable to the agent.
                assert name not in tools, f"{role}: policy denies {name} but {agent_file} `tools` lists it"


def test_every_frontmatter_grant_is_in_the_policy():
    for role, agent_file in ROLE_AGENT_FILES.items():
        _, lists = frontmatter(agent_file)
        documented = {tool_name(role, op, server) for op, server, granted, _ in access_rows(role) if granted}
        undocumented = lists.get("tools", set()) - documented
        assert not undocumented, f"{role}: {agent_file} grants {sorted(undocumented)} with no policy row"


def test_coursetools_rows_match_roles_allowlist():
    allowlist = json.loads(read(ROOT / "mcp" / "roles.allowlist.json"))
    for role in ROLE_AGENT_FILES:
        rows = {op: granted for op, server, granted, _ in access_rows(role) if server == "coursetools"}
        assert set(rows) == set(allowlist), f"{role}: coursetools rows must cover {sorted(allowlist)}"
        for op, granted in rows.items():
            assert granted == (role in allowlist[op]), f"{role}: {op} policy={granted} allow-list={role in allowlist[op]}"


def test_storage_and_retrieval_rows_match_server_allow_lists():
    storage = json.loads(read(ROOT / "mcp" / "storage" / "allow-list.json"))
    retrieval = json.loads(read(ROOT / "mcp" / "retrieval" / "allow-list.json"))["retrieve"]
    for role in ROLE_AGENT_FILES:
        for op, server, granted, _ in access_rows(role):
            if server == "storage":
                assert granted == (role in storage[op]), f"{role}: storage {op} policy={granted}"
            elif server == "retrieval":
                assert granted == retrieval[role]["granted"], f"{role}: retrieve policy={granted}"


def test_every_denial_states_its_least_privilege_basis():
    for role, section in role_sections().items():
        for op, _, granted, reason in access_rows(role):
            if not granted:
                assert reason.startswith("Least privilege:"), f"{role}: denial of {op} has no least-privilege basis"
        for skill, permitted, reason in table_after(section, "### Skill activation scope"):
            if permitted == "NO":
                assert reason.startswith("Least privilege:"), f"{role}: denial of skill {skill}"


def test_skill_scope_matches_frontmatter():
    """A role can activate skills only through the `Skill` tool, so the skill table and `tools` must agree."""
    for role, agent_file in ROLE_AGENT_FILES.items():
        rows = table_after(role_sections()[role], "### Skill activation scope")
        any_permitted = any(permitted == "YES" for _, permitted, _ in rows)
        _, lists = frontmatter(agent_file)
        has_skill_tool = "Skill" in lists.get("tools", set())
        assert has_skill_tool == any_permitted, (
            f"{role}: policy permits skills={any_permitted} but {agent_file} `tools` "
            f"{'lists' if has_skill_tool else 'does not list'} Skill"
        )


def test_file_write_row_covers_every_write_scope():
    scopes = json.loads(read(ROOT / "mcp" / "write_scopes.json"))
    for role in ROLE_AGENT_FILES:
        row = next(reason for op, server, granted, reason in access_rows(role) if op == "file_write")
        for scope in scopes.get(role, []):
            pattern = scope["pattern"]
            accepted = {pattern} if pattern.endswith("**") else {pattern, pattern.rsplit("/", 1)[-1]}
            assert any(f"`{a}`" in row for a in accepted), f"{role}: file_write row does not mention write scope {pattern}"
            assert f"`{scope['mode']}`" in row, f"{role}: file_write row does not state mode {scope['mode']}"


def test_classification_ceiling_matches_retrieval_allow_list():
    retrieval = json.loads(read(ROOT / "mcp" / "retrieval" / "allow-list.json"))["retrieve"]
    for role, section in role_sections().items():
        ceiling = field(section, "Maximum level")
        assert ceiling in ("public", "internal"), f"{role}: ceiling {ceiling} above internal"
        entry = retrieval[role]
        if entry["granted"]:
            assert CLASSIFICATION_ORDER.index(entry["classification_ceiling"]) <= CLASSIFICATION_ORDER.index(ceiling)


# ---------------------------------------------------------------------------
# Role sections: containers
# ---------------------------------------------------------------------------


def policy_container(role: str) -> tuple[set[str], bool]:
    line = field(role_sections()[role], "Container permissions")
    writable = re.search(r"\(writable: ([^)]*)\)", line)
    assert writable, f"{role}: container line has no '(writable: ...)' list"
    dirs = {item.rstrip("/") for item in re.findall(r"`([^`]+/)`", writable.group(1))}
    reaches = "no network route to storage or retrieval" not in line
    return dirs, reaches


def test_container_line_matches_run_agent_sh():
    script = run_agent_sh_roles()
    assert set(script) == set(ROLE_AGENT_FILES), "run-agent.sh roles must be the pipeline roles"
    for role in ROLE_AGENT_FILES:
        assert policy_container(role) == script[role], f"{role}: policy {policy_container(role)} != run-agent.sh {script[role]}"


def test_container_line_matches_run_agent_ps1():
    script = run_agent_ps1_roles()
    assert set(script) == set(ROLE_AGENT_FILES), "run-agent.ps1 roles must be the pipeline roles"
    for role in ROLE_AGENT_FILES:
        assert policy_container(role) == script[role], f"{role}: policy {policy_container(role)} != run-agent.ps1 {script[role]}"


def test_container_network_matches_storage_and_retrieval_grants():
    for role in ROLE_AGENT_FILES:
        needs = any(granted and server in ("storage", "retrieval") for _, server, granted, _ in access_rows(role))
        assert policy_container(role)[1] == needs, f"{role}: network route does not match its storage/retrieval grants"


# ---------------------------------------------------------------------------
# CI workflow
# ---------------------------------------------------------------------------


def test_ci_step_design_exists():
    assert (ROOT / "docs" / "ci-step-design.md").exists(), "Missing docs/ci-step-design.md"


def test_workflow_exists_at_repo_root():
    assert (ROOT / ".github" / "workflows" / "ci.yml").exists(), "Workflow must live at .github/workflows/ci.yml"


def test_workflow_does_not_hardcode_api_keys():
    workflow = read(ROOT / ".github" / "workflows" / "ci.yml")
    for pattern in (
        r"sk-ant-[A-Za-z0-9_\-]+",
        r"sk-or-[A-Za-z0-9_\-]+",
        r"(ANTHROPIC|OPENROUTER)_API_KEY\s*[:=]\s*['\"]?sk-",
    ):
        assert not re.search(pattern, workflow), (
            "Do not hardcode API keys in the workflow. Use ${{ secrets.OPENROUTER_API_KEY }}."
        )


def test_policy_gate_is_not_continue_on_error():
    workflow = read(ROOT / ".github" / "workflows" / "ci.yml")
    start = workflow.find("policy-gate:")
    assert start != -1, "Missing policy-gate job"
    end = workflow.find("\n  governed-file-gate:", start)
    assert "continue-on-error: true" not in workflow[start:end], "policy-gate must remain a real gate, not advisory."
