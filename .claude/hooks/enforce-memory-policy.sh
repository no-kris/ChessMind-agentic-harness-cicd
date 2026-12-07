#!/usr/bin/env bash
# PreToolUse hook (mcp__retrieval__* / mcp__storage__*):
# Enforces the internal classification ceiling, proj-lessons project scope,
# and calling_role attribution through system configuration rather than prompts,
# and appends an audit record to .memory/policy-audit.log for every checked call.

input=$(cat)
tool=$(jq -r '.tool_name // ""' <<<"$input")
project_id=$(jq -r '.tool_input.project_id // ""' <<<"$input")
session_id=$(jq -r '.session_id // ""' <<<"$input")
transcript_path=$(jq -r '.transcript_path // ""' <<<"$input")
ceiling=$(jq -r '.tool_input.classification_ceiling // ""' <<<"$input")
classification=$(jq -r '.tool_input.classification // ""' <<<"$input")
calling_role=$(jq -r '.tool_input.calling_role // ""' <<<"$input")

audit_log="${POLICY_AUDIT_LOG:-${CLAUDE_PROJECT_DIR:-.}/.memory/policy-audit.log}"

log_decision() {
  local decision="$1"
  local reason="${2:-}"
  local ts
  ts=$(date -u +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null || echo "")
  mkdir -p "$(dirname "$audit_log")" 2>/dev/null || true
  jq -cn \
    --arg timestamp "$ts" \
    --arg session_id "$session_id" \
    --arg transcript_path "$transcript_path" \
    --arg tool "$tool" \
    --arg project_id "$project_id" \
    --arg classification_ceiling "$ceiling" \
    --arg classification "$classification" \
    --arg calling_role "$calling_role" \
    --arg decision "$decision" \
    --arg reason "$reason" \
    '{
      timestamp: $timestamp,
      session_id: $session_id,
      transcript_path: $transcript_path,
      tool: $tool,
      project_id: $project_id,
      classification_ceiling: (if $classification_ceiling == "" then null else $classification_ceiling end),
      classification: (if $classification == "" then null else $classification end),
      calling_role: (if $calling_role == "" then null else $calling_role end),
      decision: $decision,
      reason: (if $reason == "" then null else $reason end)
    }' >> "$audit_log" 2>/dev/null || true
}

deny() {
  log_decision "deny" "$1"
  jq -n --arg r "$1" '{hookSpecificOutput: {hookEventName: "PreToolUse",
    permissionDecision: "deny",
    permissionDecisionReason: ("memory policy denied: " + $r)}}'
  exit 0
}

case "$tool" in
  mcp__retrieval__*|mcp__storage__*) ;;
  *) exit 0 ;;
esac

if [ "$project_id" != "proj-lessons" ]; then
  deny "project_id must be 'proj-lessons' (got '$project_id')"
fi

if [ "$tool" = "mcp__retrieval__retrieve" ]; then
  effective_ceiling="${ceiling:-internal}"
  case "$effective_ceiling" in
    public|internal) ;;
    *) deny "classification_ceiling '$effective_ceiling' exceeds permitted ceiling 'internal'" ;;
  esac
fi

if [ "$tool" = "mcp__storage__write_entry" ]; then
  case "$classification" in
    public|internal) ;;
    *) deny "write classification '$classification' exceeds permitted ceiling 'internal'" ;;
  esac
  if [ -z "$calling_role" ] || [ "$calling_role" = "unknown" ]; then
    deny "calling_role must be explicitly set (not empty or 'unknown')"
  fi
fi

log_decision "allow"
exit 0
