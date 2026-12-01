---
classification: confidential
project: proj-lessons
doc_type: security
---

# Known Bypass Gaps in Our Pre-Commit Secret Scanner and Container Root Guardrails

## What happened
Security audits of our pre-commit secret scanner and container root guardrails uncovered four known bypass gaps. Running container agents as `root` lets them bypass read-only file permissions, the pre-commit secret scanner misses bare tokens and can be skipped on commit, and our Bash-only guardrails do not cover file-edit tools.

Specifically, `chmod 444` does not stop `root` inside Docker—only read-only (`:ro`) mounts protect `.memory/knowledge` and `.memory/reference`. Second, `.git/hooks/pre-commit` only checks staged commits and nothing blocks `git commit --no-verify` or `-n`. Third, the scanner catches named key-value assignments and known test-key prefixes, but bare high-entropy tokens slip past. Fourth, `.claude/hooks/protect-memory.sh` checks Bash commands only, not `Write` or `Edit` calls.

## What was learned
Written rules in `CLAUDE.md` kept agents from saving or repeating fake secrets during tests, but written rules are soft controls. Our pre-commit secret scanner and container root guardrails still have real bypass paths if a script ignores policy or runs outside read-only Docker mounts.

## How to apply this
Keep `.memory/knowledge` and `.memory/reference` mounted read-only (`:ro`) in `docker-compose.yml` whenever container agents run as `root`, and never rely on `chmod 444` alone. Before granting broader agent autonomy, close the remaining bypass gaps: block `git commit --no-verify` and `-n` with a PreToolUse hook, scan for bare high-entropy tokens at write time as well as commit time, and guard file-edit tools alongside Bash.
