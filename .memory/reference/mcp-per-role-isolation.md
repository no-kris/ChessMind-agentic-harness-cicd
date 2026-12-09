---
classification: internal
project: proj-lessons
doc_type: architecture
---

# Run One MCP Server Per Role Instead of Trusting a Self-Reported Role

## What happened
Our first `coursetools` MCP server had every tool ask the caller for a `role` name and trusted whatever the agent passed in. Because all subagents share the same MCP connection and Claude Code does not tell the server which subagent is calling, any subagent could pretend to be another role and write to files it should not touch. On top of that, upgrading the `mcp` Python package to version 2 broke startup because `FastMCP` was renamed.

## What was learned
An access control check is not real security if the caller gets to choose its own role name. Role identity has to be locked in when the server starts, and MCP package versions should be pinned so updates do not break imports.

## How to apply this
Register a separate MCP server per role in `.mcp.json` (such as `coursetools_tester` or `coursetools_implementer`), lock the role with the `COURSETOOLS_ROLE` environment variable, and refuse to start if it is missing or invalid. Never add a `role` input parameter to MCP tools, enforce allowed file paths in `mcp/write_scopes.json`, and keep `mcp` pinned below version 2 (`>=1.2,<2`).
