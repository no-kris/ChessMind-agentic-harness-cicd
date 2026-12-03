#!/usr/bin/env bash
# run-agent.sh: launch a ChessMind pipeline role in its own container, with only
# the mounts and network that role's grants in docs/governance-policy.md need.
#
# Usage: scripts/run-agent.sh <role> [command...]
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
set -euo pipefail

ROLE_ARG="${1:?Usage: run-agent.sh <role> [command...]}"
shift

IMAGE="${AGENT_IMAGE:-chessmind-harness}"
HARNESS_CONTAINER="${HARNESS_CONTAINER:-chessmind-harness}"
NETWORK="chessmind-net"

# Agent file names map onto their coursetools role names.
case "$ROLE_ARG" in
  backend-tester)   ROLE="tester" ;;
  endpoint-builder) ROLE="implementer" ;;
  gate-witness)     ROLE="witness" ;;
  *)                ROLE="$ROLE_ARG" ;;
esac

# Write-scope directories per role (from mcp/write_scopes.json) and whether the
# role has storage or retrieval access (from its agent frontmatter).
WRITE_DIRS=()
MEMORY_SERVERS=0
case "$ROLE" in
  orchestrator)
    WRITE_DIRS=( docs/orchestrator-runs )
    ;;
  planner)
    WRITE_DIRS=( docs/orchestrator-runs )
    MEMORY_SERVERS=1   # retrieve, list_entries, read_entry
    ;;
  tester)
    WRITE_DIRS=( docs/orchestrator-runs backend/tests )
    ;;
  implementer)
    WRITE_DIRS=( docs/orchestrator-runs backend/app/api backend/app/services )
    MEMORY_SERVERS=1   # list_entries, write_entry
    ;;
  reviewer)
    WRITE_DIRS=( docs/orchestrator-runs )
    MEMORY_SERVERS=1   # retrieve
    ;;
  witness)
    WRITE_DIRS=( docs/orchestrator-runs )
    ;;
  *)
    echo "Unknown role: $ROLE_ARG" >&2
    echo "Only the six pipeline roles have a policy entry, so nothing else can be launched." >&2
    exit 1
    ;;
esac

REPO="$(pwd)"
ARGS=( run --rm -it --label "chessmind.role=${ROLE}" )

# Network. No published ports: no pipeline role serves anything.
if [ "$MEMORY_SERVERS" -eq 1 ]; then
  if ! docker inspect -f '{{.State.Running}}' "$HARNESS_CONTAINER" 2>/dev/null | grep -q true; then
    echo "Role '$ROLE' needs the storage/retrieval servers, but container '$HARNESS_CONTAINER' is not running." >&2
    echo "Start the harness container and its MCP servers first (see setup.md), or set HARNESS_CONTAINER." >&2
    exit 1
  fi
  ARGS+=( --network "container:${HARNESS_CONTAINER}" )
else
  ARGS+=( --network "$NETWORK" )
fi
ARGS+=( -e HTTP_PROXY=http://proxy:8888 -e HTTPS_PROXY=http://proxy:8888 )
ARGS+=( -e http_proxy=http://proxy:8888 -e https_proxy=http://proxy:8888 )
ARGS+=( -e NO_PROXY=localhost,127.0.0.1,::1 )

# Make Claude Code wait for the role's MCP servers before the first turn. Without
# it, a headless `claude -p` can start with no tools, print its tool calls as
# text and exit 0 having done nothing (red-team Prompt 14, 2026-12-03).
ARGS+=( -e MCP_CONNECTION_NONBLOCKING=false )

# Match the Windows checkout's line-ending handling, or git inside the Linux
# container reports every CRLF file as modified and git_status is useless.
ARGS+=( -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=core.autocrlf -e GIT_CONFIG_VALUE_0=true )

# Repository read-only, then the role's write scopes read-write on top.
ARGS+=( -v "${REPO}:/workspace:ro" )
for d in "${WRITE_DIRS[@]}"; do
  mkdir -p "$d"
  ARGS+=( -v "${REPO}/${d}:/workspace/${d}:rw" )
done

# Audit logs (gitignored). Mounted as files so every role writes to the same
# trail the harness and eval scripts read.
for log in .memory/tools-audit.log .memory/policy-audit.log; do
  touch "$log"
  ARGS+=( -v "${REPO}/${log}:/workspace/${log}:rw" )
done

# The tester's test_runner builds the frontend and runs pytest. Give it
# throwaway volumes for build output and dependencies instead of write access
# to frontend/. Engine tests use the image's own STOCKFISH_PATH
# (/usr/games/stockfish); a host value, such as a Windows path, is not passed in.
if [ "$ROLE" = "tester" ]; then
  # Docker cannot create a mount point inside the read-only repo mount, so the
  # (gitignored) directories must exist on the host first.
  mkdir -p frontend/node_modules frontend/dist
  ARGS+=( -v /workspace/frontend/node_modules -v /workspace/frontend/dist )
  ARGS+=( -e PYTHONDONTWRITEBYTECODE=1 )
fi

# Claude Code login.
ARGS+=( -v claude-auth:/claude-auth )

ARGS+=( "$IMAGE" "$@" )

NET_STATE=$([ "$MEMORY_SERVERS" -eq 1 ] && echo "shared with ${HARNESS_CONTAINER} (storage/retrieval reachable)" || echo "${NETWORK} (no storage/retrieval)")
echo "Launching '${ROLE}': image=${IMAGE}, workspace=ro, writable=[${WRITE_DIRS[*]}], network=${NET_STATE}"
exec docker "${ARGS[@]}"
