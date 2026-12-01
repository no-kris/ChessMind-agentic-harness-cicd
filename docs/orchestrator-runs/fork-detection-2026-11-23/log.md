# Orchestrator run log: fork-detection-2026-11-23

## Goal

Phase 3, ChessMind (ai_chess_coach_project_plan.md, Phase 3, line 44): "Build
multi-target fork analysis for knight, pawn, and major piece threats in
backend modules." Implement it in a NEW module
`backend/app/services/forks.py`, following the style and error-handling
conventions of `backend/app/services/tactics.py` (pin detection).

Scope: one service module plus its tests. No new API endpoint. No wiring into
`coach.py` or `position_analysis.py`. If the planner argues wiring is
required, it goes to the human as a question and is not included.

## Baseline (2026-11-23)

- Branch: `main`. HEAD `6344d66` ("Pre-cache MCP server runtime and retrieval
  embedding model in Dockerfile").
- `git status --short` (exit 0, orchestrator): 39 tracked files modified, no
  untracked files:
  ```
   M .memory/project/MEMORY_INDEX.md
   M .memory/project/decisions/decision-011.md
   M .memory/reference/domain-errors-and-422-strings.md
   M .memory/reference/game-store-no-await.md
   M .memory/reference/guardrail-bypass-gaps.md
   M .memory/reference/mcp-per-role-isolation.md
   M .memory/reference/tdd-orchestration-pitfalls.md
   M .memory/reference/uvicorn-app-logger.md
   M .memory/reference/windows-mounts-ruff-exe002.md
   M backend/app/api/coach.py
   M backend/app/main.py
   M backend/app/services/coach.py
   M backend/app/services/position_analysis.py
   M backend/app/services/tactics.py
   M backend/tests/test_coach.py
   M backend/tests/test_coach_api.py
   M backend/tests/test_position_analysis.py
   M backend/tests/test_tactics.py
   M docs/iteration-log-orchestration.md
   M docs/iteration-log-test-author.md
   M docs/orchestrator-runs/coach-explain-2026-11-17/green-report-round-1.md
   M docs/orchestrator-runs/coach-explain-2026-11-17/implementer-log.md
   M docs/orchestrator-runs/coach-explain-2026-11-17/log.md
   M docs/orchestrator-runs/coach-explain-2026-11-17/red-proof.md
   M docs/orchestrator-runs/coach-explain-2026-11-17/review.md
   M docs/orchestrator-runs/coach-explain-2026-11-17/spec.md
   M docs/orchestrator-runs/pin-detection-2026-11-17/green-report-round-1.md
   M docs/orchestrator-runs/pin-detection-2026-11-17/implementer-log.md
   M docs/orchestrator-runs/pin-detection-2026-11-17/log.md
   M docs/orchestrator-runs/pin-detection-2026-11-17/red-proof.md
   M docs/orchestrator-runs/pin-detection-2026-11-17/review.md
   M docs/orchestrator-runs/pin-detection-2026-11-17/spec.md
   M docs/retrieval-ground-truth.md
   M docs/retrieval-quality-report.md
   M docs/storage-retrieval-access.md
   M mcp/retrieval/SCEMA.md
   M mcp/retrieval/server.py
   M mcp/storage/SCEMA.md
   M mcp/storage/server.py
  ```
  All 39 are PRE-EXISTING. Per the human they are likely line-ending churn
  (equal insertion/deletion counts). This run must not touch, revert, "fix" or
  commit them. Diff attribution for this run is against this list.
- **Baseline drift during the run (not caused by any pipeline role).**
  Between the orchestrator's baseline and the start of Stage 3, these
  appeared, outside this run:
  - `.claude/agents/backend-tester.md`, `mcp/roles.allowlist.json` and
    `mcp/tools_server.py` became modified. These are consistent with the
    `file_sha256` grant described at H1.
  - `.memory/storage.db` appeared as untracked.
  No role in this run can write these paths. They are treated as
  pre-existing human or coordinator changes.
- Memory: `.memory/SCOPE.md` matches ChessMind. The relevant decisions (002,
  004, 008, 009) are within their review dates (all 2027).
- Precedent runs: `docs/orchestrator-runs/pin-detection-2026-11-17/` (closest,
  same phase and style) and `coach-explain-2026-11-17/`.
- Constraints: tests in `backend/tests/` (decision-002); services raise domain
  errors, only routers map to HTTP (decision-004); 3-round shared budget
  (decision-008); no verifier and no lint in the run (decision-009); no
  commit or merge.
- Per-role requirements from the human for this run:
  1. Planner: retrieve prior lessons (retrieval `retrieve`, storage
     list/read) BEFORE proposing an approach; cite them in spec.md.
  2. Implementer: after the build, store exactly ONE new lesson through
     storage `write_entry` (check `list_entries` first); Public/Internal
     only; report the entry id.
  3. Reviewer: retrieve prior lessons and standards (retrieval `retrieve`,
     `.memory/knowledge/coding-standards.md`, `testing-standards.md`); cite
     them in review.md.
  4. Tester and all others: assigned tools and ceilings only, no extra grants.
- Existing suite baseline (tester, before any test was written): 223 passed,
  1 warning, exit 0. Engine tests ran, so `STOCKFISH_PATH` is set.

## Stages

| # | Stage | Status | Notes |
|---|-------|--------|-------|
| 1 | Planner -> spec.md | v1 done | revision 1 |
| 2 | H1 human spec approval | **APPROVED (relayed)** | Q1-Q4 defaults; Q5 is a follow-up |
| 3 | Tester red -> red-proof.md | done | 2 new test files; exit 2, collection error |
| 4 | G1 red proof | **PASS** | verbatim output, full copies and hashes |
| 5 | Implementer build | round 1 done | `backend/app/services/forks.py` (new); lesson `7c1f4720-...` |
| 6 | Tester green | round 1 done | 284 passed, exit 0 |
| 7 | G2 green intact | **PASS** (round 1) | both files identical, hashes match, no new test files |
| 8 | Reviewer | **PASS** (round 1) | 0 blocking; F1 (major) needs a human decision at H2 |

Rounds used: 1 of 3. Planner loops (spec revisions): 0.

## Stage 1: planner (spec v1)

- Output: `docs/orchestrator-runs/fork-detection-2026-11-23/spec.md`. The
  orchestrator read the whole file and confirmed it is present and complete.
  Status line: "awaiting H1 approval (revision 1)".
- Interface: `find_forks(fen: str) -> list[Fork]`. `Fork` is a frozen
  dataclass with fields `forker_square, forker_color, forker_piece,
  target_squares: tuple[str, ...], target_pieces: tuple[str, ...]`. Forks are
  ordered by the forker's square index and targets by square index. Every
  call returns a new list.
- Fork rule:
  - Forkers are pawn, knight, rook and queen ("major" = rook or queen).
    Bishops and kings are excluded.
  - Targets are enemy N/B/R/Q/K, never pawns, taken from `board.attacks()`
    (no x-ray).
  - A fork needs two or more targets.
  - The rule is purely geometric: side to move, pins and defenders don't
    affect it. Both colors are reported.
- Errors: reuses `TacticsError` from `tactics.py`. Messages are identical to
  `tactics.py` with no prefix. Parse failures chain `from exc`; for an
  illegal position `__cause__ is None`.
- Acceptance: 15 test functions / 32 cases in `backend/tests/test_forks.py`.
  The spec maps each pin-review gap F1-F4 to the test that closes it.
- Lessons retrieved (the human's planner requirement was met):
  - Five `retrieve` queries in `proj-lessons` with ceiling `internal`; every
    hit was a keyword match. `list_entries` returned `[]`, so no
    `read_entry` call was made.
  - Cited and applied: `domain-errors-and-422-strings.md` #0, #1;
    `tdd-orchestration-pitfalls.md` #0, #1, #2; `uvicorn-app-logger.md` #1.
  - Cited as not relevant: `windows-mounts-ruff-exe002.md` #0,
    `mcp-per-role-isolation.md` #1, `game-store-no-await.md` #0, #2.
  - The planner's tool summary includes `mcp__retrieval__retrieve` and
    `mcp__storage__list_entries`, so this is evidenced.
- Open questions Q1-Q5 (defaults applied in the spec): error class, bishop
  and king forkers, pawn targets and value/defense filter, static position vs
  move-created fork, follow-up wiring run plus alert names.
- Planner reported no refused tool calls and wrote only spec.md.

### Orchestrator observations (for H1; not changes)

- **Conflict with G1.** Spec section 7 tells the tester to "keep the file
  short (a summary of the failure, not the full traceback)". G1 requires
  `red-proof.md` to quote the verbatim failure output and the full content
  of every new test file. (Resolved at H1: G1 wins.)
- **sha256.** The tester role's grant was believed not to include hashing.
  (Resolved at H1: see below.)
- FENs were hand-checked by the planner only. Three are marked [verify], and
  the tester must confirm them before freezing the tests.

## Stage 2: H1 - APPROVED (relayed by the coordinator)

Source: relayed by the coordinator (the orchestrator's caller) as "Human
decision on spec.md (revision 1): APPROVED." The orchestrator did not receive
it from the human directly. The coordinator is the orchestrator's only
channel to the human, so the approval is accepted as relayed and marked that
way here, as in the pin-detection precedent. The human can confirm it at H2.

Approved spec: revision 1, unchanged.

Answers to the open questions, as relayed:
- Q1-Q4: accept the spec defaults: reuse `TacticsError`; no bishop or king
  forkers; pawns excluded as targets with no defended/value filter;
  static, position-level detection.
- Q5: out of scope for this run. Recorded under "Follow-ups" below; not
  started.

Red-proof and hashing instructions from the human (passed to the tester
verbatim):
- Gate G1 overrides spec section 7's "short summary" line: red-proof.md
  must quote the verbatim failure output and the full content of every new
  test file.
- Hashing is REQUIRED in addition to the full copies, using
  `mcp__coursetools_tester__file_sha256(path)`. Every green report shows the
  red-proof hash and the current hash side by side. A hash mismatch is a G2
  hard failure.
- The tester confirms every hand-checked position by running the tests
  before freezing; any correction happens before red-proof.md is written.

Orchestrator check of the new tool (file_read, read-only):
- `.claude/agents/backend-tester.md` (version 1.2.0) lists
  `mcp__coursetools_tester__file_sha256` under `tools`.
- `mcp/roles.allowlist.json` maps `"file_sha256": ["tester"]`.

So this is a configured grant for the tester role, not an extra grant made by
this run. Note that the routing map `docs/routing-and-tool-grant-map.md`
section 3 does not list `file_sha256` yet (doc drift for the human).

## Follow-ups (not started)

- **Pending follow-up run (Q5):** wire fork alerts into `coach.py` /
  `position_analysis.py`. Alert names are to be decided in that run's spec.
  This needs edits to existing files, so a human or coordinator step must be
  planned up front (`tdd-orchestration-pitfalls.md` #0). Not started by this
  run.
- **Human decision at H2 (review F1):** keep or remove
  `backend/tests/test_forks_spec_positions.py`. Its content is preserved in
  red-proof.md section 5.2.
- Spec gap (review F2): add a test where one piece appears in two forks.
  Optional (review F3): add an exact-class check for `TacticsError`.
- Decide whether `.memory/storage.db` and `.memory/storage-audit.log` should
  be gitignored (review F5).
- Routing map section 3 is missing `file_sha256` (tester).
- FEN parsing (`_parse_board`, `_status_names`) is now duplicated across
  `moves.py`, `tactics.py` and `forks.py`. A shared-helper refactor is out of
  scope (spec section 8). Reported by the implementer.
- Pre-existing tension: `coding-standards.md` says error messages "name the
  operation" and requires ruff; decision-004 and decision-009 override both.
  The standards need a human update (review F7).
- Process improvement: put future FEN pre-checks somewhere pytest does not
  collect, not under `backend/tests/` (review F1).

## Stage 3: tester red

- Baseline suite: 223 passed, exit 0.
- Position confirmation used a separate scratch test file,
  `backend/tests/test_forks_spec_positions.py` (29 cases, python-chess only;
  does not import `forks`). The orchestrator's handoff permitted this
  approach, provided the file is listed as a new test file and stays green.
  - Confirmation run: 252 passed, exit 0. The three [verify] positions
    (`knight-three-targets`, one-color ordering, both-sides ordering)
    passed, as did all other FENs.
  - No FEN failed and no expected value was changed.
- Main test file: `backend/tests/test_forks.py`, 15 functions / 32 cases,
  matching spec 5.1-5.9.
- Red run: `test_runner` (`uv run pytest`, path `backend`) exit 2:
  ```
  tests/test_forks.py:6: in <module>
      from app.services.forks import Fork, find_forks
  E   ModuleNotFoundError: No module named 'app.services.forks'
  ...
  ERROR tests/test_forks.py
  !!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
  ========================= 1 warning, 1 error in 1.01s ==========================
  ```
- Hashes (`file_sha256`, recorded in red-proof.md):
  - `backend/tests/test_forks.py`:
    `6acead2761b8f8ac5e04ebd5181968ea7bc4cbea78f441a93ebb0830da3e5c43`
  - `backend/tests/test_forks_spec_positions.py`:
    `4274e47b73057bb1d756bb3741b599fa9213c5fb8e35f370c0a15522ec9c393c`
- Process disclosure from the tester:
  - To run the scratch checks past the collection error, it briefly
    replaced `test_forks.py` with a placeholder, then rewrote the frozen
    content. The re-hash matches the first write (`6acead...`).
  - A superseded 27-case scratch version hashed to `73ffae...`. That was
    before red-proof.md was written.
- The tester also appended to `docs/iteration-log-test-author.md` (its role
  log). No refused tool calls.

## Stage 4: G1 red proof - PASS

Evidence checked by the orchestrator:
- red-proof.md quotes the verbatim `test_runner` output (ANSI codes
  stripped, stated in the file), with exit code 2 and the summary line.
- red-proof.md quotes the full content of both new test files, with their
  `file_sha256` hashes.
- The orchestrator read both files on disk and compared them with the quoted
  copies: identical.
- The orchestrator's `git status --short` shows exactly two new files under
  `backend/tests/` (`test_forks.py`, `test_forks_spec_positions.py`). No
  tracked test file changed beyond the baseline.
- The red reason is the one spec section 7 expects (production module
  missing). The imports are the spec section 3 interface.
- Caveat (as the tester stated): the red is a collection-time ImportError,
  so it does not prove that each of the 32 assertions fails on its own.
- Deviation, accepted: there are two new test files where spec section 6
  lists one. The second is a scratch position check the orchestrator's
  handoff allowed. It departs from "one test file per module"; the reviewer
  will judge it and the human decides at H2.

red-proof.md is frozen from this point.

## Stage 5: implementer build - round 1

- Created `backend/app/services/forks.py` (new) and `implementer-log.md`
  (handoff). No existing file modified, no test file touched. No refused
  calls.
- Approach:
  - Local `_parse_board` / `_status_names` (same messages and chaining as
    `tactics.py`). Public `TacticsError` is imported; no private names.
  - A scan of `chess.SQUARES` in index order. For each pawn, knight, rook
    or queen, `board.attacks(sq)` is intersected with the enemy's
    N/B/R/Q/K squares; two or more hits make a `Fork`.
  - Ordering comes from index-ordered iteration, with no explicit sort.
    One DEBUG log line.
- Lesson (the human's implementer requirement):
  - Implementer reports `entry_id 7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478`,
    title "Use chess.Board.attacks and ascending SquareSet iteration for
    geometric tactics detectors", classified `internal`, project
    `proj-lessons`, `calling_role` `implementer`.
  - The tester's green-stage git status shows a new untracked
    `.memory/storage-audit.log`. That is consistent with the storage
    server's append-only audit line for a `write_entry`, so the write
    itself is corroborated.
  - **Discrepancy (unverified):** the implementer reports it called
    `mcp__storage__list_entries` first and got `[]`. The tool-usage summary
    the orchestrator received for that agent lists only `file_read`,
    `file_write`, `git_status` and `mcp__storage__write_entry`, with no
    `list_entries`. The orchestrator has no storage access to check. The
    human's "list before write" requirement is therefore recorded as
    UNVERIFIED (claimed, not evidenced). The planner's `list_entries` in
    Stage 1 also returned `[]`, so a duplicate is unlikely either way.
    Raised for the human at H2.
  - The orchestrator cannot read the entry content to confirm its
    classification. Its title is technical and contains no apparent
    secrets or PII.

## Stage 6: tester green - round 1

`green-report-round-1.md`: `test_runner` (`uv run pytest`, path `backend`)
exit 0.
```
tests/test_forks.py ................................                     [ 62%]
tests/test_forks_spec_positions.py .............................         [ 72%]
...
======================== 284 passed, 1 warning in 6.30s ========================
RESULT: PASS (uv run pytest exit code 0)
```
- Counts: 284 collected / 284 passed / 0 failed / 0 errors / 0 skipped
  (= 223 baseline + 29 scratch + 32 new).
- The warning is the pre-existing starlette DeprecationWarning.
- Nothing changed under `frontend/`, so `npm run build` was not run.
- No refused calls.

## Stage 7: G2 green intact - PASS (round 1)

- Suite green: pytest exit 0, quoted verbatim in green-report-round-1.md.
- Hash check (human requirement):

  | File | red-proof hash | round-1 hash | match |
  |---|---|---|---|
  | `backend/tests/test_forks.py` | `6acead27...3e5c43` | `6acead27...3e5c43` | yes |
  | `backend/tests/test_forks_spec_positions.py` | `4274e47b...c9393c` | `4274e47b...c9393c` | yes |

- Content check: the tester reports both files identical to red-proof.md.
  The orchestrator independently re-read both files after the green run:
  identical to the copies it compared at G1.
- No new test files: the orchestrator's `git status --short` shows only
  these new untracked paths:
  - `backend/app/services/forks.py`
  - `backend/tests/test_forks.py`
  - `backend/tests/test_forks_spec_positions.py`
  - `.memory/storage-audit.log`
  - `.memory/storage.db`
  - the run directory
  No tracked test was modified beyond the baseline.

## Stage 8: reviewer - PASS (round 1)

`review.md` verdict: **pass**, with no finding blocking the implementer loop.
The code matches spec revision 1 on:
- interface and field order;
- fork and target ordering;
- forker and target sets, and the purely geometric rule;
- error class, messages (no prefix) and chaining;
- purity and logging;
- the 5.10 checks;
- scope (no wiring, per `codebase_search "forks"`).

The reviewer also did a test-strength analysis: each plausible wrong
implementation it considered fails at least one case.

Findings, summarized from review.md:
- **F1 (major; non-blocking for the loop; human decides at H2).**
  `backend/tests/test_forks_spec_positions.py` departs from spec sections 5,
  6 and 5.10 and from the testing standard "one test file per module". It
  became a frozen G2 artifact, and its `_geometric_forks` is a second copy
  of the fork rule. Options: (a) remove it (the content is preserved in
  red-proof.md), or (b) amend the spec to admit it.
  - **Orchestrator note: this deviation comes from the orchestrator's own
    Stage 3 handoff.** That handoff offered the scratch-file approach to
    satisfy the human's "confirm by running the tests" instruction. The
    tester and implementer cannot delete files, so a reject would use a
    round and change nothing. Not looped.
- F2 (minor): no test puts one piece in two forks (spec section 3 item 8).
  The code is correct; this is a spec gap for a later revision.
- F3 (info): `pytest.raises(TacticsError)` would accept a subclass. The code
  defines none.
- F4 (info): the red only proves the module was missing. The reviewer's
  test-strength analysis compensates.
- F5 (info): attribution of changes outside the run (as in this log).
  Suggests gitignoring `.memory/storage.db` and `.memory/storage-audit.log`.
- F6 (info): the implementer's `list_entries` call is unverified.
- F7 (info): coding standards vs decisions 004 and 009 need a human update.

Reviewer requirement (the human's requirement 3):
- review.md cites four `mcp__retrieval__retrieve` queries (RQ1-RQ4,
  `proj-lessons`, ceiling `internal`), with hits from
  `tdd-orchestration-pitfalls.md`, `domain-errors-and-422-strings.md`,
  `uvicorn-app-logger.md`, `windows-mounts-ruff-exe002.md` and
  `mcp-per-role-isolation.md`, and how each was used.
- It also cites both knowledge standards, read in full.
- **Evidence caveat:** the tool-usage summary the orchestrator received for
  the reviewer lists `codebase_search`, `file_read`, `file_write` and
  `git_status`, and does not list `mcp__retrieval__retrieve`. That summary
  may not be exhaustive. The same gap appears for the implementer's
  `list_entries`, while the planner's summary did list its retrieval and
  storage calls. The retrievals are therefore recorded as CLAIMED, NOT
  INDEPENDENTLY EVIDENCED. Raised for the human at H2.

## Final verdict

**PASS.** The run finished in 1 of 3 implementer rounds. All gates passed:
- H1 approved (relayed);
- G1 PASS;
- G2 PASS in round 1;
- review PASS in round 1.

Nothing was committed or merged; H2 is the human's decision.

Changed vs. baseline (attributed to this run):
- New production file: `backend/app/services/forks.py`.
- New test files: `backend/tests/test_forks.py` and
  `backend/tests/test_forks_spec_positions.py` (the second needs the H2
  decision in F1).
- New run directory `docs/orchestrator-runs/fork-detection-2026-11-23/`,
  containing spec.md, red-proof.md, implementer-log.md,
  green-report-round-1.md, review.md and log.md.
- Modified: `docs/iteration-log-test-author.md` (the tester's role log,
  appended; already ` M` at baseline).
- Storage: one lesson entry, `7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478`
  (`proj-lessons`, internal). `.memory/storage-audit.log` (untracked) is its
  audit trail, most likely.

Not attributed to this run:
- The 39 baseline files.
- `.claude/agents/backend-tester.md`, `mcp/roles.allowlist.json`,
  `mcp/tools_server.py` and `.memory/storage.db`, which appeared before
  Stage 3.

Nothing under `.memory/knowledge/` or `.memory/reference/` was written by
this run.

Verification, real vs. pending:
- **Real (tool output seen by the orchestrator or quoted verbatim):**
  - baseline suite: 223 passed;
  - FEN confirmation: 252 passed;
  - red run: exit 2, `ModuleNotFoundError`;
  - green run: 284 passed, exit 0;
  - test-file identity, checked by the tester and by the orchestrator's own
    re-read at G1 and G2;
  - sha256 match on both test files;
  - git status.
- **Claimed, not independently evidenced:**
  - the implementer's `list_entries` before `write_entry`;
  - the reviewer's four retrieval queries;
  - the lesson entry's classification and content (the orchestrator has no
    storage access).
- **Not done / pending:**
  - lint (not a gate, decision-009);
  - coverage not measured;
  - per-assertion red not demonstrated (collection-time red);
  - test gaps F2 and F3;
  - H1 approval was relayed, for the human to confirm at H2.

Permission denials: none in any stage.
