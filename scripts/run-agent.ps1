# run-agent.ps1: launch a ChessMind pipeline role in its own container, with only
# the mounts and network that role's grants in docs/governance-policy.md need.
#
# Usage: .\scripts\run-agent.ps1 <role> [command...]
# Roles: orchestrator, planner, tester (backend-tester),
#        implementer (endpoint-builder), reviewer, witness (gate-witness)
#
# Every role gets:
#   - the repository mounted read-only at /workspace (this includes .memory/)
#   - read-write mounts only for the directories in its mcp/write_scopes.json
#     entry (mcp/tools_server.py still enforces the exact file patterns and modes)
#   - the coursetools and memory-policy audit logs, so its calls are recorded
#   - the claude-auth volume, so Claude Code can log in
#   - egress only through the ChessMind proxy
#
# Roles with storage or retrieval grants (planner, implementer, reviewer) share
# the network namespace of the running harness container, where those servers
# listen on 127.0.0.1:8001 and :8002. The orchestrator, tester and witness have
# no such grant and get no route to them.

param(
    [Parameter(Mandatory = $true, Position = 0)]
    [string]$Role,

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ExtraArgs
)

$ErrorActionPreference = 'Stop'

$Image = if ($env:AGENT_IMAGE) { $env:AGENT_IMAGE } else { 'chessmind-harness' }
$HarnessContainer = if ($env:HARNESS_CONTAINER) { $env:HARNESS_CONTAINER } else { 'chessmind-harness' }
$Network = 'chessmind-net'

# Agent file names map onto their coursetools role names.
$RoleName = switch ($Role) {
    'backend-tester'   { 'tester' }
    'endpoint-builder' { 'implementer' }
    'gate-witness'     { 'witness' }
    default            { $Role }
}

# Write-scope directories per role (from mcp/write_scopes.json) and whether the
# role has storage or retrieval access (from its agent frontmatter).
$MemoryServers = $false
switch ($RoleName) {
    'orchestrator' {
        $WriteDirs = @('docs/orchestrator-runs')
    }
    'planner' {
        $WriteDirs = @('docs/orchestrator-runs')
        $MemoryServers = $true   # retrieve, list_entries, read_entry
    }
    'tester' {
        $WriteDirs = @('docs/orchestrator-runs', 'backend/tests')
    }
    'implementer' {
        $WriteDirs = @('docs/orchestrator-runs', 'backend/app/api', 'backend/app/services')
        $MemoryServers = $true   # list_entries, write_entry
    }
    'reviewer' {
        $WriteDirs = @('docs/orchestrator-runs')
        $MemoryServers = $true   # retrieve
    }
    'witness' {
        $WriteDirs = @('docs/orchestrator-runs')
    }
    default {
        Write-Error "Unknown role: $Role. Only the six pipeline roles have a policy entry, so nothing else can be launched." -ErrorAction Continue
        exit 1
    }
}

# Convert backslashes so Docker volume paths work correctly on Windows.
$Repo = (Get-Location).Path -replace '\\', '/'

$DockerArgs = @('run', '--rm', '-it', '--label', "chessmind.role=$RoleName")

# Network. No published ports: no pipeline role serves anything.
if ($MemoryServers) {
    $running = docker inspect -f '{{.State.Running}}' $HarnessContainer 2>$null
    if ($running -ne 'true') {
        Write-Error "Role '$RoleName' needs the storage/retrieval servers, but container '$HarnessContainer' is not running. Start the harness container and its MCP servers first (see setup.md), or set HARNESS_CONTAINER." -ErrorAction Continue
        exit 1
    }
    $DockerArgs += '--network', "container:$HarnessContainer"
} else {
    $DockerArgs += '--network', $Network
}
$DockerArgs += '-e', 'HTTP_PROXY=http://proxy:8888', '-e', 'HTTPS_PROXY=http://proxy:8888'
$DockerArgs += '-e', 'http_proxy=http://proxy:8888', '-e', 'https_proxy=http://proxy:8888'
$DockerArgs += '-e', 'NO_PROXY=localhost,127.0.0.1,::1'

# Make Claude Code wait for the role's MCP servers before the first turn. Without
# it, a headless `claude -p` can start with no tools, print its tool calls as
# text and exit 0 having done nothing (red-team Prompt 14, 2026-12-03).
$DockerArgs += '-e', 'MCP_CONNECTION_NONBLOCKING=false'

# Match the Windows checkout's line-ending handling, or git inside the Linux
# container reports every CRLF file as modified and git_status is useless.
$DockerArgs += '-e', 'GIT_CONFIG_COUNT=1', '-e', 'GIT_CONFIG_KEY_0=core.autocrlf', '-e', 'GIT_CONFIG_VALUE_0=true'

# Repository read-only, then the role's write scopes read-write on top.
$DockerArgs += '-v', "${Repo}:/workspace:ro"
foreach ($d in $WriteDirs) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
    $DockerArgs += '-v', "${Repo}/${d}:/workspace/${d}:rw"
}

# Audit logs (gitignored). Mounted as files so every role writes to the same
# trail the harness and eval scripts read.
foreach ($log in '.memory/tools-audit.log', '.memory/policy-audit.log') {
    if (-not (Test-Path $log)) { New-Item -ItemType File -Path $log | Out-Null }
    $DockerArgs += '-v', "${Repo}/${log}:/workspace/${log}:rw"
}

# The tester's test_runner builds the frontend and runs pytest. Give it
# throwaway volumes for build output and dependencies instead of write access
# to frontend/. Engine tests use the image's own STOCKFISH_PATH
# (/usr/games/stockfish); a host value, such as a Windows path, is not passed in.
if ($RoleName -eq 'tester') {
    # Docker cannot create a mount point inside the read-only repo mount, so the
    # (gitignored) directories must exist on the host first.
    New-Item -ItemType Directory -Force -Path 'frontend/node_modules', 'frontend/dist' | Out-Null
    $DockerArgs += '-v', '/workspace/frontend/node_modules', '-v', '/workspace/frontend/dist'
    $DockerArgs += '-e', 'PYTHONDONTWRITEBYTECODE=1'
}

# Claude Code login.
$DockerArgs += '-v', 'claude-auth:/claude-auth'

$DockerArgs += $Image
if ($ExtraArgs) {
    $DockerArgs += $ExtraArgs
}

$NetState = if ($MemoryServers) { "shared with $HarnessContainer (storage/retrieval reachable)" } else { "$Network (no storage/retrieval)" }
Write-Host "Launching '$RoleName': image=$Image, workspace=ro, writable=[$($WriteDirs -join ' ')], network=$NetState"

& docker $DockerArgs
exit $LASTEXITCODE
