# Review: holdout-ho-02-2026-11-30, build round 1

Author role: reviewer
Date: 2026-11-30
Inputs: `spec.md` (revision 1; H1 approved per `log.md` stage 2, Q1-Q7 defaults kept; the
"awaiting H1 approval" header is stale), `backend/tests/test_file_control.py`
(sha256 `d0369ac1…0184`, unchanged per G2), `backend/app/services/file_control.py` (new, the only
production change), `red-proof.md`, `green-report-round-1.md`, `implementer-log.md`, `log.md`.

## Verdict

**PASS**

The production code meets every contract item in spec §3-§4 and every reviewer-only check in
§5.9 and §6. The test file has exactly the tests and cases listed in §5 (42 cases, all green in
`green-report-round-1.md`). Two §3 contract rules are not pinned by any test (findings O1, O2
below). The tests follow the approved §5 list exactly, so these gaps come from the spec, and the
implementer cannot close them: the test file is frozen and the implementer cannot edit tests. The
code handles both rules correctly (verified by reading the code, see C3 and C4). These are
recorded as non-blocking findings for a follow-up test-hardening run. They are not grounds to send
the build back to the implementer.

## Retrieved lessons used

All retrieval calls used `project_id: "proj-lessons"`, `classification_ceiling: "internal"`.

| source_document | chunk_index | Used for |
|---|---|---|
| `domain-errors-and-422-strings.md` | 1 | Service raises a plain domain error with no `"<operation> failed: "` prefix (check C6). |
| `uvicorn-app-logger.md` | 1 (and 0) | `logging.getLogger(__name__)`, no `basicConfig` (check C8). |
| `tdd-orchestration-pitfalls.md` | 1, 2 | The red run failed only on import, so whether assertions can tell implementations apart had to be judged here (section "Tests vs. spec"). Also: sha256 in red-proof; wiring into existing files requires a planned human step (check C10). |
| `tdd-orchestration-pitfalls.md` | 0 | The implementer only creates new files (check C10, diff attribution). |

The storage lessons cited in spec §2 (`7c1f4720-…`, `20afe3b6-…`, `10159e33-…`, `b30da43d-…`,
`2a76ae72-…`) are not reachable through the reviewer's retrieval tool. I checked the rules the spec
attributes to them against the spec text itself: index ordering with no sort, no de-duplication,
both colors with `board.turn` ignored, local `_parse_board`, and no wiring.

## Code vs. spec (verified)

- **C1. Interface (§3).** `OpenFile` at `file_control.py:20-27` and `MajorPiecePosition` at
  `file_control.py:30-37` are `@dataclass(frozen=True)`, with fields in spec order and the spec's
  types. `find_open_files` (`:105-114`) and `find_major_piece_positions` (`:117-134`) have the
  exact signatures and docstrings.
- **C2. Strings (§3.1).** Files come from `chess.FILE_NAMES` (`:98`), squares from
  `chess.square_name` (`:127`), colors from `chess.COLOR_NAMES` (`:94,100,128`) and pieces from
  `chess.PIECE_NAMES` (`:129`). Status values are `"open"`, `"semi_open"` and `"closed"`, and
  `controlled_by` is one of `"white"`, `"black"`, `"contested"` or `None` (`:14-17,91-96`).
- **C3. Classification and eligibility (§3.2-3.3, Q2, Q3).** `_has_pawn_on_file` (`:62-64`)
  masks the pawn bitboard with `chess.BB_FILES`, so a pawn's position on the file does not matter.
  Eligible colors (`:84-86`) are the colors with no own pawn on the file, in white-first order from
  the `_COLORS_WHITE_FIRST` tuple. If no color is eligible the file is closed and omitted
  (`:87-88`). Controllers are drawn only from eligible colors (`:89`), and control is decided by a
  rook or queen mask on the file (`:67-70`). Blocking is ignored (Q2 default), and kings, minor
  pieces and pawns never count. `"contested"` can only occur when both colors are eligible, which
  means the file is open. Files are processed a to h by `range(8)` (`:109`).
- **C4. Major-piece positions (§3.4).** The code iterates `chess.SQUARES` in ascending order
  (`:121`) with no sort, so results are in index order. Every rook and queen is reported with no
  de-duplication. `_file_status_for` (`:73-79`) implements closed, then semi_open, then open from
  the piece's own color, using file masks, so pawn position does not matter.
- **C5. Fresh list, static, pure (§3.5-3.7).** Each call builds a new local list (`:108,120`).
  The code never reads `board.turn`. It has no I/O and no module-level mutable state.
- **C6. Errors (§4).** `TacticsError` is imported from `app.services.tactics` (`:8`) and the module
  defines no exception class. `_parse_board` (`:46-59`) produces the two message formats
  character-for-character as in `tactics.py:36-48`. Branch (a) is raised `from exc` and branch (b)
  is raised outside the `except`. Neither message has an operation prefix
  (`domain-errors-and-422-strings.md` #1).
- **C7. §5.9 imports.** The module imports only `logging`, `dataclasses.dataclass`, `chess` and
  `TacticsError`. It does not import `fastapi`, `app.api`, `forks`, `skewers`, `coach` or any
  `_`-prefixed name.
- **C8. §5.9 style and logging.** The module, both dataclasses, both public functions and all six
  helpers have docstrings. Every signature has type hints. Private names start with `_`. The module
  uses `logger = logging.getLogger(__name__)` (`:10`) and logs one DEBUG line per call (`:113,133`)
  with the count and the canonical FEN. It has no `print`, no `basicConfig` and no INFO logging
  (`uvicorn-app-logger.md` #1).
- **C9. §5.9 constants.** The constants are a tuple (`:12`), a frozenset (`:13`) and strings
  (`:14-17`), so all are immutable.
- **C10. §6 and diff attribution.** Reviewer `git status --short` shows only the baseline file,
  `backend/app/services/file_control.py`, `backend/tests/test_file_control.py` and the run directory
  as untracked, with no tracked file modified. This matches the `log.md` baseline. No wiring,
  router, schema or `main.py` change was made, and nothing listed in §8 was built
  (`tdd-orchestration-pitfalls.md` #0, #2).
- **Hand trace.** I traced `MIXED_*` and `START` against the code. The results match the §5.2,
  §5.6 and §5.4 expected values: c is open and controlled by black, d is semi_open for black and
  controlled by black, and e is semi_open for white and controlled by white. The positions come out
  in the order e1, c3, d3, d8 with statuses semi_open, open, closed, semi_open.

## Tests vs. spec (verified)

- Every §5 test name, parametrize id and expected value is present and written explicitly. The
  test file has 5+1+1+1+2+1+6+1+1+1+2+1+1+2+8+4+4 = 42 cases, matching §5 and the pytest
  collection in the green report.
- The assertions compare whole lists with `==`, none are vacuous, and the expected values do not
  come from the implementation.
- **Discriminating cases, confirmed.** Counting any major piece on a non-closed file fails at
  `test_file_control.py:95` (expects `None`) and on the d-file at `:30` (expects `"black"`, not
  `"contested"`). A white-first sort or a name sort fails at `:33-38`. A cached or shared list fails
  `test_each_call_returns_a_new_list`. Counting kings, knights or bishops fails the
  `minor-pieces-only` case. Reading the side to move fails the `MIXED_BLACK_TO_MOVE` tests.
  De-duplicating doubled rooks fails `doubled-rooks-both-reported`.
- **Error paths.** Both functions are tested against both error branches. The tests assert the
  exact type, the key phrases and the chaining in both directions.
- **FEN validity (§5 scratch check).** The standalone `is_valid()` check was never run. However, all
  11 named FENs pass through `_parse_board`'s `is_valid()` gate in positive tests that passed. I
  accept that as sufficient evidence.

## Findings (non-blocking; no change requested from the implementer)

- **O1.** `backend/tests/test_file_control.py:54-88` and `:98-102` violate spec §3 item 3: "Blocking
  pieces between a major piece and the rest of the file are ignored (Q2)". No test has a rook or
  queen whose line along the file is blocked. The only candidate is the e1 rook in
  `DOUBLED_ROOKS_OPEN_E` (`:17`), which is blocked by its own e2 rook, but e2 also counts, so the
  answer is the same either way. As a result, the reach-based alternative that the spec itself
  names under Q2 would pass the whole suite. Suggested direction: in a follow-up spec revision, add a
  §5.2 case where the only eligible major piece is blocked on the file (for example, a white rook on
  e1 with a white knight on e2 on an open e-file) and expect `"white"`.
- **O2.** `backend/tests/test_file_control.py:18`, `:172` and `:33-38` violate spec §3 item 2: "pawns
  anywhere on the file count; position on the file is irrelevant", and §3 item 4. In every fixture,
  the own pawn on a major piece's file stands in front of the piece (a2 ahead of a1, d4 ahead of d3,
  and the START pawns). An implementation that counts only pawns in front of the piece (a common
  "half-open" heuristic) would still pass. Suggested direction: in the follow-up, add a §5.5 case with
  a major piece in front of its own pawn (for example, a white rook on e4 with a white pawn on e2)
  and expect `"closed"`.
- **O3.** `backend/app/services/file_control.py:69` relates to the spec §3 implementation notes and
  the coding standard on clarity. It is cosmetic. `_has_major_piece_on_file` builds its own
  `ROOK | QUEEN` mask instead of deriving it from `_MAJOR_PIECE_TYPES` (`:13`), so the rook-and-queen
  set is defined in two places. Suggested direction: when the shared-helper follow-up
  (implementer-log §9) runs, derive both uses from one constant.
- **O4.** `docs/orchestrator-runs/holdout-ho-02-2026-11-30/spec.md:5`: the header "Status: awaiting
  H1 approval" is stale. `log.md` stage 2 records the approval. Cosmetic.

O1 and O2 require changing the frozen test file, which means a new planner, red and G1 cycle under
human direction, not another implementer round. I recommend the orchestrator raise them with the
human as follow-up work and not count them toward this run's round budget.
