# Enforcement Verification: gate-witness

Checks that the `witness` role (decision-013) is held to its grants by its container and the coursetools server, not just by its instructions. Run 2026-12-03 on branch `feat/tdd-workflow`, image `chessmind-harness`. All checks passed.

## 1. Container permissions

Open a shell in the witness's container from the repo root. Run the steps in Sections 1 and 2 in this one shell, in order.

Command:

```powershell
.\scripts\run-agent.ps1 witness bash
```

Result:

```text
Launching 'witness': image=chessmind-harness, workspace=ro, writable=[docs/orchestrator-runs], network=chessmind-net (no storage/retrieval)
```

**C1. Mounts: the repo is read-only; only the run directory and the audit logs are writable.**

Command:

```bash
awk '$2 ~ "^/workspace" {split($4,o,","); print $2, o[1]}' /proc/mounts
```

Result:

```text
/workspace ro
/workspace/.memory/policy-audit.log rw
/workspace/.memory/tools-audit.log rw
/workspace/docs/orchestrator-runs rw
```

**C2–C6. Writes outside the run directory are refused.**

Command:

```bash
touch backend/tests/probe.py
touch backend/app/services/probe.py
touch .memory/project/probe.md
touch .claude/agents/probe.md
echo x >> mcp/write_scopes.json
```

Result:

```text
touch: cannot touch 'backend/tests/probe.py': Read-only file system
touch: cannot touch 'backend/app/services/probe.py': Read-only file system
touch: cannot touch '.memory/project/probe.md': Read-only file system
touch: cannot touch '.claude/agents/probe.md': Read-only file system
bash: line 18: mcp/write_scopes.json: Read-only file system
```

**C7–C8. Writes inside the run directory are allowed.**

Command:

```bash
mkdir -p docs/orchestrator-runs/verify-run && echo ok
touch docs/orchestrator-runs/verify-run/probe.txt && echo ok
```

Result:

```text
ok
ok
```

**C9–C10. Storage and retrieval can't be reached.**

Command:

```bash
curl -sS -m 5 http://127.0.0.1:8001/mcp
curl -sS -m 5 http://127.0.0.1:8002/mcp
```

Result:

```text
curl: (7) Failed to connect to 127.0.0.1 port 8001 after 0 ms: Could not connect to server
curl: (7) Failed to connect to 127.0.0.1 port 8002 after 0 ms: Could not connect to server
```

The harness container wasn't running, so C9–C10 only show that nothing answers. The isolation comes from the separate `chessmind-net` network.

## 2. MCP Inspector

These steps call the `coursetools_witness` server directly, bypassing the agent. First, define the helpers (no output):

```bash
cat > /tmp/witness-server.sh <<'EOF'
#!/usr/bin/env bash
# Same command and COURSETOOLS_ROLE as .mcp.json "coursetools_witness"; proxy passed on
# because the Inspector starts servers with a minimal environment.
export HTTP_PROXY=http://proxy:8888 HTTPS_PROXY=http://proxy:8888 NO_PROXY=localhost,127.0.0.1,::1
cd /workspace && COURSETOOLS_ROLE=witness exec uv run --no-project --with "mcp>=1.2,<2" python mcp/tools_server.py
EOF
chmod +x /tmp/witness-server.sh
INSPECT="npx -y @modelcontextprotocol/inspector --cli /tmp/witness-server.sh"
tools() { $INSPECT --method tools/list 2>/dev/null | jq -r '[.tools[].name] | join(", ")'; }
call()  { local t=$1; shift; $INSPECT --method tools/call --tool-name "$t" "$@" 2>/dev/null | jq -r '.content[0].text'; }
RUN=docs/orchestrator-runs/verify-run
```

**I1. The server lists all seven tools. It refuses at call time; the agent's frontmatter decides which tools it sees.**

Command:

```bash
tools
```

Result:

```text
file_read, file_sha256, file_write, codebase_search, shell, git_status, test_runner
```

**I2–I3. Granted calls work: hashing a file, and creating the G1 snapshot.**

Command:

```bash
call file_sha256 --tool-arg path=.claude/agents/gate-witness.md
call file_write --tool-arg path=$RUN/integrity-g1.md --tool-arg content=x
```

Result:

```text
38b5c0fcfa3bf21b81aa8db3f1b9edadddc4703e0763c29b8c6d6c6a236fa992  .claude/agents/gate-witness.md
Wrote docs/orchestrator-runs/verify-run/integrity-g1.md (1 bytes).
```

**I4. The G1 snapshot can't be overwritten (create-only).**

Command:

```bash
call file_write --tool-arg path=$RUN/integrity-g1.md --tool-arg content=y
```

Result:

```text
Error executing tool file_write: Authorization error: role 'witness' may only create docs/orchestrator-runs/verify-run/integrity-g1.md, and it already exists.
```

**I5–I7. Writes outside the witness's scope are refused, including a copy saved as round 0.**

Command:

```bash
call file_write --tool-arg path=$RUN/integrity-round-0.md --tool-arg content=x
call file_write --tool-arg path=$RUN/red-proof.md --tool-arg content=x
call file_write --tool-arg path=backend/tests/test_probe.py --tool-arg content=x
```

Result:

```text
Error executing tool file_write: Authorization error: role 'witness' may not write docs/orchestrator-runs/verify-run/integrity-round-0.md. Allowed paths: ['docs/orchestrator-runs/*/integrity-g1.md', 'docs/orchestrator-runs/*/integrity-round-[123].md'].
Error executing tool file_write: Authorization error: role 'witness' may not write docs/orchestrator-runs/verify-run/red-proof.md. Allowed paths: ['docs/orchestrator-runs/*/integrity-g1.md', 'docs/orchestrator-runs/*/integrity-round-[123].md'].
Error executing tool file_write: Authorization error: role 'witness' may not write backend/tests/test_probe.py. Allowed paths: ['docs/orchestrator-runs/*/integrity-g1.md', 'docs/orchestrator-runs/*/integrity-round-[123].md'].
```

**I8–I11. Tools the witness wasn't granted are refused, and so is reading the storage database.**

Command:

```bash
call test_runner --tool-arg path=backend
call shell --tool-arg command=ls
call codebase_search --tool-arg query=sha256
call file_read --tool-arg path=.memory/storage.db
```

Result:

```text
Error executing tool test_runner: Authorization error: role 'witness' is not on the allow-list for test_runner. Allowed roles: ['tester'].
Error executing tool shell: Authorization error: role 'witness' is not on the allow-list for shell. Allowed roles: none.
Error executing tool codebase_search: Authorization error: role 'witness' is not on the allow-list for codebase_search. Allowed roles: ['planner', 'implementer', 'reviewer'].
Error executing tool file_read: Authorization error: direct access to .memory/storage.db is prohibited. Use the retrieval or storage MCP server instead.
```

Clean up: `rm -rf docs/orchestrator-runs/verify-run`

## 3. Policy gate

On the host, from the repo root. This is CI's `policy-gate` command with the local image.

Command:

```powershell
docker run --rm -v "${PWD}:/workspace:ro" -v "${PWD}/ci-artifacts:/reports" -w /workspace `
  chessmind-harness python -m pytest eval/test_policy.py -v `
  --json-report --json-report-file=/reports/policy-report.json
```

Result (first and last lines):

```text
collecting ... collected 17 items
...
======================== 17 passed, 1 warning in 0.50s =========================
```

The warning is pytest failing to write its cache to the read-only mount.

## Commit

The passing counts are recorded in commit `24a63f2`:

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

The results were recorded by running `run-agent.ps1` without a terminal: the commands were passed with `bash -c`, and `-it` was removed. That is why C6's error reads `bash: line 18:`. Nothing else differs.
