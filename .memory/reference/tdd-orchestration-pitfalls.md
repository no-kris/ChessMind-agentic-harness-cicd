---
classification: internal
project: proj-lessons
doc_type: testing
---

# Avoid Weak Red Test Runs, Oversized Proof Files, and Surprise Edits to `main.py`

## What happened
When we ran our multi-agent TDD workflow on pin detection and the coach explain endpoint, three practical issues slowed us down. First, the pin-detection red run stopped immediately on a missing-module import error, so individual test assertions were never actually proven to fail. Second, the explain run's `red-proof.md` file grew to 53 KB, which was too big for the tester agent to read back during the freeze check. Third, wiring the new router into `backend/app/main.py` was blocked because the implementer agent is only allowed to create new files, not edit existing tracked ones.

## What was learned
Automated TDD checks break down when proof files get too big to read or when a task requires editing an existing entrypoint file that the builder role cannot touch. Also, a red run that only fails to import code does not prove the test logic itself works.

## How to apply this
Store `sha256` file hashes in `red-proof.md` so agents can verify tests did not change without reading huge files. Whenever a new feature needs to be wired into an existing file like `backend/app/main.py`, include a clear coordinator or human step in the plan up front. Where possible, structure API tests so red runs fail on real behavior checks rather than only missing imports.
