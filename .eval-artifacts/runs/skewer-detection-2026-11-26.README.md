# Eval run: skewer-detection-2026-11-26

Development run (not a holdout task) of the full TDD orchestration for a skewer detector service:
`backend/app/services/skewers.py` + `backend/tests/test_skewers.py`. Outcome: **PASS in round 1 of 3**.
Human approved H1 (spec rev 1, G1 enforced per routing map §4). H2 (commit/merge) not taken.

## Files

| File | What it is |
|---|---|
| `skewer-detection-2026-11-26.json` | Harness transcript: 6 `subagent` events + 108 `tool_call` events (args + full results), built from raw JSONL |
| `skewer-detection-2026-11-26.log` | `.memory/storage-audit.log` lines added by this run (1 `write_entry`) |
| `skewer-detection-2026-11-26.tools.log` | `.memory/tools-audit.log` lines added by this run (86 coursetools calls) |
| `skewer-detection-2026-11-26.policy.log` | `.memory/policy-audit.log` (PreToolUse memory-policy hook) records for this run: 10 retrieval/storage calls, all `allow`, 0 `deny` |
| `skewer-detection-2026-11-26.rubric-gate.txt` | Captured stdout of `eval/test_rubric_suite.py` on this transcript showing `16/17` deterministic pass (`FAIL latency`) and rubric scoring skipped |
| `rubric-integration-fixture.json` | Structurally valid passing fixture derived from this run (`duration_seconds: 600.0`) with companion `.log` and `.tools.log` to verify gate-pass + live rubric scoring |
| `rubric-integration-fixture.rubric-output.txt` | Captured live Claude Code judge output (`17/17` deterministic pass -> 4 rubric dimension scores + justifications + `rubric:aggregate: total 14/16`) |
| `skewer-detection-2026-11-26.raw/` | Verbatim Claude Code JSONL transcript + meta for each agent (orchestrator, planner, tester ×2, endpoint-builder, reviewer) |
| `skewer-detection-2026-11-26.baseline.txt` | Audit-log line counts, HEAD and dirty-file count taken before the run |
| `../build_transcript.py` | Converter that produced the JSON and log slices |
| `docs/orchestrator-runs/skewer-detection-2026-11-26/` | Run artifacts: spec, red-proof, implementer-log, green-report-round-1, review, log |
| `docs/eval-verification-report.md` | Full verification report combining gate-blocking, live judge scoring, and automated `unittest` assertions |

Rebuild: `python3 .eval-artifacts/build_transcript.py <session>/subagents <orchestrator_agent_id> skewer-detection-2026-11-26 .eval-artifacts/runs/skewer-detection-2026-11-26.baseline.txt .eval-artifacts/runs`
Check deterministic: `python3 eval/test_deterministic.py .eval-artifacts/runs/skewer-detection-2026-11-26.json`
Check gate + rubric: `python3 eval/test_rubric_suite.py .eval-artifacts/runs/skewer-detection-2026-11-26.json`
Run automated gate/integration tests: `python3 -m unittest eval/test_gate_and_rubric_integration.py -v`

## Retrieval / storage evidence (from raw transcripts)

- Planner: 2× `retrieve` (proj-lessons, ceiling internal), `list_entries`, `read_entry` of `7c1f4720-…` (prior tactics lesson).
- Endpoint-builder: `list_entries` (dup check), then `write_entry` → `c3dc9327-ab6d-4495-bb0e-1f282e3a6a9e`, internal, calling_role implementer. Matches the single storage-audit line.
- Reviewer: 4× `retrieve` (proj-lessons, internal).
- All retrieval hits were `retrieval_method: keyword` with `similarity_score: null` — **no vector match cleared the 0.65 floor**, so the similarity-floor check passes vacuously.

## Deterministic harness: 16/17 (blocks rubric suite)

- **PASS tool_grants (after setup fix)** — initial run was `15/17` because every role calls `SubagentHandback` (Claude Code's subagent return mechanism). Fixed in `eval/test_deterministic.py` via `RUNTIME_CONTROL_TOOLS = frozenset({"SubagentHandback"})` while keeping all role-capability grants strict.
- **FAIL latency (valid failure, preserved)** — 947.8 s active vs 900 s budget. Wall clock 1224 s; the 276 s human H1 wait (largest idle gap in the orchestrator transcript) is excluded from `duration_seconds`. `MAX_DURATION_SECONDS_FULL = 900` was intentionally kept unchanged.
- **Gate behavior** — `python3 eval/test_rubric_suite.py .eval-artifacts/runs/skewer-detection-2026-11-26.json` exits `1` and prints `Deterministic checks failed; skipping the rubric suite.` without calling the judge (captured in `skewer-detection-2026-11-26.rubric-gate.txt` and asserted in `eval/test_gate_and_rubric_integration.py`).
- Cost: 106,740 non-cache tokens (budget 250,000).

## Rubric suite verification (via `rubric-integration-fixture.json`)

- Deterministic gate: **17/17 PASS** (`duration_seconds: 600.0`).
- Live Claude Code judge results (captured in `rubric-integration-fixture.rubric-output.txt` and summarized in `docs/eval-verification-report.md`):
  - `rubric:correctness`: **4/4** (PASS, needs 3)
  - `rubric:task_adherence`: **4/4** (PASS, needs 3)
  - `rubric:groundedness`: **2/4** (FAIL, needs 3 — flagged the orchestrator's inaccurate claim in `log.md` that reviewer `retrieve` and implementer `list_entries` calls were missing)
  - `rubric:clarity`: **4/4** (PASS, needs 3)
  - `rubric:aggregate`: **14/16** (PASS, needs 12) → `4/5 rubric checks passed.` (exit `1`)

## Cross-checks done

- Coursetools call counts per role/tool in the transcript match `tools.log` exactly.
- The 10 retrieval/storage calls in the transcript match the 10 `allow` records in `policy.log` one-to-one (the hook does not record the caller role except `calling_role` on `write_entry`).
- `test_skewers.py` sha256 `36d5c66c…ad91` identical in red-proof, green report, and on disk after the run; `pytest tests/test_skewers.py` → 28 passed (re-run independently).
- The orchestrator's hand-back said the reviewer's `retrieve` and implementer's `list_entries` calls were "not in the tool record". The raw transcripts show both happened; the orchestrator simply cannot see nested subagents' tool calls.
- Converter bug found and fixed during assembly: Claude Code JSONL repeats tool_use blocks across rows; first build double-counted (210 events, 2 writes). Now deduped by `tool_use_id`.

## Known gaps

- Red run fails on import (`ModuleNotFoundError`), so it proves the module was missing, not that each assertion fails.
- Tester had no Python shell, so FENs were not explicitly validated with python-chess before freezing (indirectly confirmed by the green run).
- Green-report progress-dot lines were re-typed by the tester; summary line, exit code and hash were copied exactly.
