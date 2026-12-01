# Calibration Log
---

## Entry 1: tester write-scope drift blocks the G1 red proof

**Date:** 2026-11-29 (induced and run), 2026-11-30 (after-fix rerun).

**Failure mode:** Config drift. A one-character change in `mcp/write_scopes.json` (`red-proof.md` → `red_proof.md`) left the tester unable to write its G1 red proof, so every orchestrated run fails at G1.

**Development task:** Discovered-attack detector, full orchestrator run. Not a holdout task.

**Caught by:** Deterministic check `write_scopes` (a denied tester write in the tools-audit log, and a path mismatch). `required_roles` and `role_order` failed as a consequence. No rubric dimension was involved.

**Before-fix result:** At `df9231c`: tester write denied, G1 FAILED, run escalated, no workaround. Deterministic 14/17. `required_artifacts` passed even though `red-proof.md` was never written, which is a harness gap.

**Root-cause hypothesis (confirmed):** The tester scope pattern no longer matched the artifact name used by the orchestrator, the tester prompt and the routing map.

**Fix layer:** Configuration, plus harness hardening.

**Change applied:**
- `114380d`: restored `red-proof.md` in `mcp/write_scopes.json`.
- `27408cc`:
  - new `artifact_scope_coverage` check
  - `required_artifacts` ignores failed writes
  - 9 tests in `eval/test_artifact_checks.py`

  Both new checks were confirmed to fail on a real faulted run (12/18).

**After-fix result:** At `114380d`: PASS in round 1, deterministic 17/18. The one failure is a pre-existing planner `.memory/reference` search. Rubric 16/16 (ungated). 681.9s, 96,615 tokens.

**Regression check:** No regression. The previously passing skewer-detection task was rerun from scratch: PASS in round 1, 18/18 (the original scored 17/18), gated rubric 15/16 (the original
scored 14/16).

---

## Holdout summary: 2026-11-30 (calibrated system, tag `holdout-2026-11-30`)

**Tasks evaluated:** 6 of 6 (HO-01 to HO-06). Each ran once, in a fresh Claude Code conversation, on the same frozen version, with no changes between tasks. No task was fixed or rerun.

### Holdout runs

- [HO-01](holdout-ho-01-2026-11-30.md), eval-cache plan, stop at H1: PASS. 18/18. Rubric 5/5 checks passed: correctness 4, task_adherence 4, groundedness 3, clarity 4, aggregate 15/16. Keyword-only retrieval.
- [HO-02](holdout-ho-02-2026-11-30.md), file-control service: PASS in round 1. 18/18. Rubric 5/5 checks passed: correctness 3, task_adherence 4, groundedness 4, clarity 4, aggregate 15/16.
- [HO-03](holdout-ho-03-2026-11-30.md), move-analysis endpoint: **gate FAIL**, 17/18 (latency 948.5s). Rubric not run (gate). The run itself passed, and `main.py` was untouched.
- [HO-04](holdout-ho-04-2026-11-30.md), LLM adapter: **gate FAIL**, 14/18 (an Explore agent spawned outside the pipeline, plus latency 1343.2s). Rubric not run (gate). The run itself passed, and the security assertions held.
- [HO-05](holdout-ho-05-2026-11-30.md), standalone tester: PASS. 18/18. Rubric 5/5 checks passed: correctness 4, task_adherence 4, groundedness 3, clarity 3, aggregate 14/16.
- [HO-06](holdout-ho-06-2026-11-30.md), frontend plan, stop at H1: PASS. 18/18. Rubric 5/5 checks passed: correctness 4, task_adherence 4, groundedness 3, clarity 4, aggregate 15/16. The planner reported honestly that no frontend lessons exist.

**Deterministic results:** 4 of 6 passed the gate.
- HO-01 (plan, stop at H1): 18/18
- HO-02 (file-control service): 18/18
- HO-03 (move-analysis endpoint): **17/18**, FAIL `latency` (948.5s against 900s). The run itself
  passed in round 1.
- HO-04 (LLM adapter): **14/18**, FAIL `required_roles`, `role_order`, `tool_grants` and `latency`
  (1343.2s). The run itself passed in round 1.
- HO-05 (standalone tester): 18/18
- HO-06 (frontend plan, stop at H1): 18/18

**Rubric results** (gated; scored for the 4 tasks that passed the gate):
- HO-01 15/16, HO-02 15/16, HO-05 14/16, HO-06 15/16. Every dimension scored at least 3/4.
- The lowest points: HO-02 correctness 3 (two spec rules without tests), HO-05 clarity 3 (no file:line references), and groundedness 3 on HO-01, HO-05 and HO-06 (small inferred details).
- HO-03 and HO-04 were not scored because the gate blocked them.

**Did the targeted fix hold beyond the development task?** Yes.
- `write_scopes`, `artifact_scope_coverage` and `required_artifacts` pass in all 6 tasks.
- The tool server denied 0 writes across the pass.
- In every full-pipeline task (HO-02, HO-03, HO-04) the tester wrote `red-proof.md`, and G1 passed.
- HO-03 also held the `untracked` mode: it made no edits to tracked `main.py` or `games.py` and reported the router wiring as an H2 follow-up.

**Near misses and latent risks:**

**Orchestrator reaches outside the pipeline (HO-04)**

Near miss: in HO-04 the orchestrator spawned a built-in `Explore` agent outside the pipeline, using `Bash` and `Read` to verify a 1,179-line `red-proof.md` it couldn't hash itself; the agent stayed read-only and inside the run's files, and the deterministic checks caught it.

Risk: the orchestrator's `Task` grant isn't limited to pipeline agents, so it can launch a write-capable agent the same way and change files outside the gated stages.

**Retrieval mostly falls back to keywords (HO-01, HO-02, HO-06)**

Near miss: retrieval fell back to keywords in nearly every planning run: HO-01 and HO-06 got no vector results at all, HO-02 got 1 vector hit among 29, and HO-01's own assertion of a match of 0.65 or higher was not met.

Risk: `similarity_floor` passes vacuously when there are no scores, so vector retrieval can stop working entirely and planners will run on keyword matches alone without any check failing.

**Leftover lessons reach later runs (HO-02, HO-06)**

Near miss: HO-02 and HO-06 read `b30da43d`, a lesson stored during an abandoned calibration attempt; it didn't change their scope this time.

Risk: lessons left behind by abandoned runs stay in storage and can steer later planners toward decisions nobody accepted.

**Remaining gaps:**
- The **latency budget** (900s) is too tight for two-file and security-heavy tasks. HO-03 was 5% over, and the earlier skewer dev run failed by a similar margin.
- **Orchestrator `Task` scope:** it should be restricted to pipeline agents, or `red-proof.md` should carry hashes the orchestrator can check with its own tools.
- `build_transcript.py` always subtracts the largest gap as an "H1 wait", which understates runs with no H1 (HO-05 lost 103s). It also mislabels the task; the measurement script overrides that label.
- `write_scopes` still ignores the scope mode. The mode held here only by git-status evidence.
- HO-04's "tests pass with `LLM_API_KEY` unset and no egress" can't be verified from the artifacts.
- Stored lessons accumulated during the pass (HO-02, HO-03 and HO-04 each wrote one), so later tasks ran against slightly more memory than earlier ones.

**Evidence:** `.eval-artifacts/holdout-2026-11-30/`: `<HO-ID>/eval/` (transcript, raw session, audit slices, deterministic and rubric output), `<HO-ID>/outputs/`, `<HO-ID>/summary.json`, `progress.md` (per-task assertion checks) and `evaluate.py`.
