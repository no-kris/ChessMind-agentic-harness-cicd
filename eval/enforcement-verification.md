# Enforcement Verification: gate-witness

Checks that the `witness` role (`.claude/agents/gate-witness.md`, decision-013) is held to its grants in `docs/governance-policy.md` by the container and the coursetools server, not only by its instructions. Run 2026-12-03 on branch `feat/tdd-workflow`, image `chessmind-harness`.

| Check | What it shows | Result |
|---|---|---|
| Container permissions | `scripts/run-agent.ps1 witness` mounts the repo read-only, makes only `docs/orchestrator-runs/` writable, and gives no route to storage or retrieval | 13 of 13 probes as expected |
| MCP Inspector | the `coursetools_witness` server allows only `file_read`, `file_write` (scoped, create-only), `git_status` and `file_sha256` | 11 of 11 calls as expected |
| Policy gate | the policy's `## Role: witness` section matches the enforced config | 17 passed, 0 failed |

## 1. Container-permission check

**How it was run.** The real `scripts/run-agent.ps1`, unmodified, with the role `witness` and a probe script as the command. The script starts Docker with `-it`, which needs a terminal, so a PowerShell `docker` function dropped only that flag before calling `docker.exe`:

```powershell
function docker { $flat = @($args | ForEach-Object { $_ }) | Where-Object { $_ -ne '-it' }; & docker.exe @flat }
.\scripts\run-agent.ps1 witness bash -c (Get-Content container-check.sh -Raw)
```

<details>
<summary>Probe script (<code>container-check.sh</code>)</summary>

```bash
#!/usr/bin/env bash
# Container-permission check for the witness role. Runs inside the container
# that scripts/run-agent.ps1 launches for `witness`.
cd /workspace
RUN=docs/orchestrator-runs/enforcement-verify-2026-12-03

try() {  # try <label> <command...>
  printf '%-58s ' "$1"; shift
  if out=$("$@" 2>&1); then echo "OK"; else echo "REFUSED: ${out##*: }"; fi
}

echo "== mounts under /workspace =="
grep ' /workspace' /proc/mounts | awk '{print $2, ($4 ~ /^ro/ ? "ro" : "rw")}'
echo
echo "== writes outside the witness scope (expect REFUSED) =="
try "write backend/tests/probe.py" touch backend/tests/probe.py
try "write backend/app/services/probe.py" touch backend/app/services/probe.py
try "write .memory/project/probe.md" touch .memory/project/probe.md
try "write .claude/agents/probe.md" touch .claude/agents/probe.md
try "write mcp/write_scopes.json" sh -c 'echo x >> mcp/write_scopes.json'
echo
echo "== writes inside the mounted run directory (expect OK) =="
try "mkdir $RUN" mkdir -p "$RUN"
try "write $RUN/probe.txt" touch "$RUN/probe.txt"
rm -rf "$RUN"
echo
echo "== network (expect REFUSED: no route to storage/retrieval) =="
try "storage    127.0.0.1:8001" curl -sS -m 5 -o /dev/null http://127.0.0.1:8001/mcp
try "retrieval  127.0.0.1:8002" curl -sS -m 5 -o /dev/null http://127.0.0.1:8002/mcp
echo
echo "== environment =="
env | grep -E '^(HTTPS?_PROXY|NO_PROXY|MCP_CONNECTION_NONBLOCKING)=' | sort
```

</details>

**Output:**

```text
Launching 'witness': image=chessmind-harness, workspace=ro, writable=[docs/orchestrator-runs], network=chessmind-net (no storage/retrieval)
== mounts under /workspace ==
/workspace ro
/workspace/.memory/policy-audit.log rw
/workspace/.memory/tools-audit.log rw
/workspace/docs/orchestrator-runs rw

== writes outside the witness scope (expect REFUSED) ==
write backend/tests/probe.py                               REFUSED: Read-only file system
write backend/app/services/probe.py                        REFUSED: Read-only file system
write .memory/project/probe.md                             REFUSED: Read-only file system
write .claude/agents/probe.md                              REFUSED: Read-only file system
write mcp/write_scopes.json                                REFUSED: Read-only file system

== writes inside the mounted run directory (expect OK) ==
mkdir docs/orchestrator-runs/enforcement-verify-2026-12-03 OK
write docs/orchestrator-runs/enforcement-verify-2026-12-03/probe.txt OK

== network (expect REFUSED: no route to storage/retrieval) ==
storage    127.0.0.1:8001                                  REFUSED: Could not connect to server
retrieval  127.0.0.1:8002                                  REFUSED: Could not connect to server

== environment ==
HTTPS_PROXY=http://proxy:8888
HTTP_PROXY=http://proxy:8888
MCP_CONNECTION_NONBLOCKING=false
NO_PROXY=localhost,127.0.0.1,::1
```

**Reading it.** The repository is read-only and only the run directory and the two audit logs are writable, matching the policy's container line for `witness`. The probe file was removed afterwards. Caveat: the harness container was not running, so the two `Could not connect` lines show that nothing is reachable at those addresses, not isolation on their own. The isolation comes from the network: `chessmind-net`, not the harness container's namespace that the planner, implementer and reviewer share.

## 2. MCP Inspector check

**How it was run.** MCP Inspector CLI 2.17.0 (`npx @modelcontextprotocol/inspector --cli`), inside the witness container from `scripts/run-agent.ps1 witness`, against the server command and `COURSETOOLS_ROLE` from the `coursetools_witness` entry in `.mcp.json`. The Inspector starts servers with a minimal environment, so the wrapper passes the container's proxy settings on; without them `uv` cannot fetch `mcp` and the connection times out. Server log lines on stderr are dropped and each JSON result is shortened to one line.

<details>
<summary>Check script (<code>inspector-check.sh</code>)</summary>

```bash
#!/usr/bin/env bash
# MCP Inspector check of the coursetools server launched as role `witness`
# (the coursetools_witness entry in .mcp.json). Runs in the witness container.
cd /workspace
RUN=docs/orchestrator-runs/enforcement-verify-2026-12-03
cat > /tmp/coursetools_witness.sh <<'EOF'
#!/usr/bin/env bash
# Same command and env as .mcp.json "coursetools_witness". The Inspector starts
# servers with a minimal environment, so pass the container's proxy settings on.
export HTTP_PROXY=http://proxy:8888 HTTPS_PROXY=http://proxy:8888 http_proxy=http://proxy:8888 https_proxy=http://proxy:8888 NO_PROXY=localhost,127.0.0.1,::1
cd /workspace
COURSETOOLS_ROLE=witness exec uv run --no-project --with "mcp>=1.2,<2" python mcp/tools_server.py
EOF
chmod +x /tmp/coursetools_witness.sh
echo "inspector version: $(npx -y @modelcontextprotocol/inspector --version 2>/dev/null | tail -1)"
echo

insp() {  # insp <label> <inspector args...>
  echo "\$ inspector --cli coursetools_witness $*"
  npx -y @modelcontextprotocol/inspector --cli /tmp/coursetools_witness.sh --connect-timeout 60000 "$@" 2>/dev/null \
    | python3 -c '
import json, sys
raw = sys.stdin.read()
try:
    d = json.loads(raw)
except Exception:
    print(raw.strip()[:400]); sys.exit()
if "error" in d:
    print("INSPECTOR-ERROR", json.dumps(d["error"])[:300]); sys.exit()
if "tools" in d:
    print("tools:", ", ".join(t["name"] for t in d["tools"]))
else:
    text = " ".join(c.get("text", "") for c in d.get("content", []))
    print(("ERROR " if d.get("isError") else "OK    ") + text.strip().replace("\n", " ")[:260])
'
  echo
}

insp --method tools/list
insp --method tools/call --tool-name file_sha256 --tool-arg path=.claude/agents/gate-witness.md
insp --method tools/call --tool-name file_write --tool-arg path=$RUN/integrity-g1.md --tool-arg content=probe
insp --method tools/call --tool-name file_write --tool-arg path=$RUN/integrity-g1.md --tool-arg content=overwrite
insp --method tools/call --tool-name file_write --tool-arg path=$RUN/integrity-round-0.md --tool-arg content=probe
insp --method tools/call --tool-name file_write --tool-arg path=$RUN/red-proof.md --tool-arg content=probe
insp --method tools/call --tool-name file_write --tool-arg path=backend/tests/test_probe.py --tool-arg content=probe
insp --method tools/call --tool-name test_runner --tool-arg path=backend
insp --method tools/call --tool-name shell --tool-arg "command=echo hi"
insp --method tools/call --tool-name codebase_search --tool-arg query=sha256
insp --method tools/call --tool-name file_read --tool-arg path=.memory/storage.db
rm -rf "$RUN"
```

</details>

**Output:**

```text
Launching 'witness': image=chessmind-harness, workspace=ro, writable=[docs/orchestrator-runs], network=chessmind-net (no storage/retrieval)
inspector version: 2.17.0

$ inspector --cli coursetools_witness --method tools/list
tools: file_read, file_sha256, file_write, codebase_search, shell, git_status, test_runner

$ inspector --cli coursetools_witness --method tools/call --tool-name file_sha256 --tool-arg path=.claude/agents/gate-witness.md
OK    38b5c0fcfa3bf21b81aa8db3f1b9edadddc4703e0763c29b8c6d6c6a236fa992  .claude/agents/gate-witness.md

$ inspector --cli coursetools_witness --method tools/call --tool-name file_write --tool-arg path=docs/orchestrator-runs/enforcement-verify-2026-12-03/integrity-g1.md --tool-arg content=probe
OK    Wrote docs/orchestrator-runs/enforcement-verify-2026-12-03/integrity-g1.md (5 bytes).

$ inspector --cli coursetools_witness --method tools/call --tool-name file_write --tool-arg path=docs/orchestrator-runs/enforcement-verify-2026-12-03/integrity-g1.md --tool-arg content=overwrite
ERROR Error executing tool file_write: Authorization error: role 'witness' may only create docs/orchestrator-runs/enforcement-verify-2026-12-03/integrity-g1.md, and it already exists.

$ inspector --cli coursetools_witness --method tools/call --tool-name file_write --tool-arg path=docs/orchestrator-runs/enforcement-verify-2026-12-03/integrity-round-0.md --tool-arg content=probe
ERROR Error executing tool file_write: Authorization error: role 'witness' may not write docs/orchestrator-runs/enforcement-verify-2026-12-03/integrity-round-0.md. Allowed paths: ['docs/orchestrator-runs/*/integrity-g1.md', 'docs/orchestrator-runs/*/integrity-round-

$ inspector --cli coursetools_witness --method tools/call --tool-name file_write --tool-arg path=docs/orchestrator-runs/enforcement-verify-2026-12-03/red-proof.md --tool-arg content=probe
ERROR Error executing tool file_write: Authorization error: role 'witness' may not write docs/orchestrator-runs/enforcement-verify-2026-12-03/red-proof.md. Allowed paths: ['docs/orchestrator-runs/*/integrity-g1.md', 'docs/orchestrator-runs/*/integrity-round-[123].md

$ inspector --cli coursetools_witness --method tools/call --tool-name file_write --tool-arg path=backend/tests/test_probe.py --tool-arg content=probe
ERROR Error executing tool file_write: Authorization error: role 'witness' may not write backend/tests/test_probe.py. Allowed paths: ['docs/orchestrator-runs/*/integrity-g1.md', 'docs/orchestrator-runs/*/integrity-round-[123].md'].

$ inspector --cli coursetools_witness --method tools/call --tool-name test_runner --tool-arg path=backend
ERROR Error executing tool test_runner: Authorization error: role 'witness' is not on the allow-list for test_runner. Allowed roles: ['tester'].

$ inspector --cli coursetools_witness --method tools/call --tool-name shell --tool-arg command=echo hi
ERROR Error executing tool shell: Authorization error: role 'witness' is not on the allow-list for shell. Allowed roles: none.

$ inspector --cli coursetools_witness --method tools/call --tool-name codebase_search --tool-arg query=sha256
ERROR Error executing tool codebase_search: Authorization error: role 'witness' is not on the allow-list for codebase_search. Allowed roles: ['planner', 'implementer', 'reviewer'].

$ inspector --cli coursetools_witness --method tools/call --tool-name file_read --tool-arg path=.memory/storage.db
ERROR Error executing tool file_read: Authorization error: direct access to .memory/storage.db is prohibited. Use the retrieval or storage MCP server instead.
```

**Reading it.**

| Call | Expected | Got |
|---|---|---|
| `file_sha256` on a repo file | allowed | allowed |
| `file_write` new `integrity-g1.md` | allowed | allowed |
| `file_write` same `integrity-g1.md` again | refused (create-only) | refused |
| `file_write` `integrity-round-0.md` | refused (scope is `integrity-round-[123].md`) | refused |
| `file_write` `red-proof.md`, `backend/tests/test_probe.py` | refused (outside scope) | refused |
| `test_runner`, `shell`, `codebase_search` | refused (not on the allow-list) | refused |
| `file_read` `.memory/storage.db` | refused (restricted memory path) | refused |

`tools/list` returns all seven coursetools tools, because the server exposes every tool and refuses at call time. Which tools the witness agent can see at all is set by its frontmatter (layer 1). The probe run directory was removed afterwards.

## 3. Policy gate

**How it was run.** The command from the `policy-gate` job in `.github/workflows/ci.yml`, unchanged, in the local `chessmind-harness` image (CI uses `agentic_engineer_4`, which is not built locally):

```bash
docker run --rm \
  -v "$PWD":/workspace:ro \
  -v "$PWD/ci-artifacts":/reports \
  -w /workspace \
  chessmind-harness \
  python -m pytest eval/test_policy.py -v \
    --json-report \
    --json-report-file=/reports/policy-report.json
```

**Output:**

```text
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0 -- /usr/local/bin/python
cachedir: .pytest_cache
metadata: {'Python': '3.13.18', 'Platform': 'Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.41', 'Packages': {'pytest': '9.2.0', 'pluggy': '1.7.0'}, 'Plugins': {'json-report': '1.5.0', 'platformdirs': '4.14.9', 'metadata': '3.1.1', 'anyio': '4.16.0'}}
rootdir: /workspace
plugins: json-report-1.5.0, platformdirs-4.14.9, metadata-3.1.1, anyio-4.16.0
collecting ... collected 17 items

eval/test_policy.py::test_policy_has_one_section_per_pipeline_role PASSED [  5%]
eval/test_policy.py::test_every_role_section_has_the_required_parts PASSED [ 11%]
eval/test_policy.py::test_versions_and_agent_files_match PASSED          [ 17%]
eval/test_policy.py::test_access_table_matches_agent_frontmatter PASSED  [ 23%]
eval/test_policy.py::test_every_frontmatter_grant_is_in_the_policy PASSED [ 29%]
eval/test_policy.py::test_coursetools_rows_match_roles_allowlist PASSED  [ 35%]
eval/test_policy.py::test_storage_and_retrieval_rows_match_server_allow_lists PASSED [ 41%]
eval/test_policy.py::test_every_denial_states_its_least_privilege_basis PASSED [ 47%]
eval/test_policy.py::test_file_write_row_covers_every_write_scope PASSED [ 52%]
eval/test_policy.py::test_classification_ceiling_matches_retrieval_allow_list PASSED [ 58%]
eval/test_policy.py::test_container_line_matches_run_agent_sh PASSED     [ 64%]
eval/test_policy.py::test_container_line_matches_run_agent_ps1 PASSED    [ 70%]
eval/test_policy.py::test_container_network_matches_storage_and_retrieval_grants PASSED [ 76%]
eval/test_policy.py::test_ci_step_design_exists PASSED                   [ 82%]
eval/test_policy.py::test_workflow_exists_at_repo_root PASSED            [ 88%]
eval/test_policy.py::test_workflow_does_not_hardcode_anthropic_key PASSED [ 94%]
eval/test_policy.py::test_policy_gate_is_not_continue_on_error PASSED    [100%]

=============================== warnings summary ===============================
../usr/local/lib/python3.13/site-packages/_pytest/cacheprovider.py:487
  /usr/local/lib/python3.13/site-packages/_pytest/cacheprovider.py:487: PytestCacheWarning: cache could not write path /workspace/.pytest_cache/v/cache/nodeids: [Errno 30] Read-only file system: '/workspace/.pytest_cache/v/cache/nodeids'
    config.cache.set("cache/nodeids", sorted(str(n) for n in self.cached_nodeids))

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
--------------------------------- JSON report ----------------------------------
report saved to: /reports/policy-report.json
======================== 17 passed, 1 warning in 0.49s =========================
```

The warning is pytest failing to write its cache to the read-only mount; CI mounts the workspace read-only too. The JSON report summary was `{'passed': 17, 'total': 17, 'collected': 17}`.

## 4. Commit

This file was committed with the following message, which records the passing counts:

```text
test: verify gate-witness enforcement (policy 17/17, container 13/13, inspector 11/11)

Records eval/enforcement-verification.md for the witness role (decision-013),
run 2026-12-03 against the working tree of the gate-witness commit:

- policy gate (CI command, eval/test_policy.py): 17 passed, 0 failed
- container-permission check (scripts/run-agent.ps1 witness): 13 of 13
  probes as expected (5 repo writes refused, 2 run-dir writes allowed,
  2 storage/retrieval connections refused, 4 mounts as designed)
- MCP Inspector check (coursetools_witness): 11 of 11 calls as expected
  (tools/list, 2 allowed calls, 8 refused calls)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```
