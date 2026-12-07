# Implementer log: holdout-ho-02-2026-11-30 (round 1)

Author role: implementer (endpoint-builder)
Date: 2026-11-30
Inputs: `spec.md` (revision 1, H1-approved per `log.md`), `red-proof.md` (G1 PASS),
`backend/tests/test_file_control.py` (sha256 `d0369ac1...0184` per red-proof; not modified).

Orientation: `.memory/SCOPE.md` matches ChessMind; `MEMORY_INDEX.md` read, no active
entry past its review date; `.memory/knowledge/coding-standards.md` consulted.

## 1. Files created

- `backend/app/services/file_control.py` (new, untracked). The only production change.
- This log.

No existing file was modified (`tactics.py`, `forks.py`, `skewers.py`, `coach.py`, tests,
routers, `main.py` untouched). `git status --short` before writing showed only the run
baseline file, the test file and this run directory.

## 2. Public interface delivered (spec §3)

| Name | Location | Notes |
|---|---|---|
| `OpenFile` | `file_control.py:20-27` | `@dataclass(frozen=True)`, fields `file, file_status, open_for, controlled_by` in spec order |
| `MajorPiecePosition` | `file_control.py:30-37` | `@dataclass(frozen=True)`, fields `square, color, piece, file_status` |
| `find_open_files(fen) -> list[OpenFile]` | `file_control.py:105-114` | files a->h via `range(8)`, no sort |
| `find_major_piece_positions(fen) -> list[MajorPiecePosition]` | `file_control.py:117-134` | iterates `chess.SQUARES` ascending, no sort, no de-duplication |
| `TacticsError` | imported at `file_control.py:8` | only name imported from `app.services.tactics`; no new exception class |

Private helpers (all docstringed and typed): `_status_names` (40), `_parse_board` (46),
`_has_pawn_on_file` (62), `_has_major_piece_on_file` (67), `_file_status_for` (73),
`_open_file_at` (82). Local copies of the FEN helpers; no `_` name is imported from any module.
Constants (12-17) are a tuple, a frozenset and `str`s, all immutable and `_`-prefixed, so
the module's public names are exactly the four in spec §3 plus `logger`.
`logger = logging.getLogger(__name__)` (line 10); one DEBUG line per call (113, 133);
no INFO, no `print`, no `basicConfig`. No `fastapi`/`app.api` import. No I/O, engine or LLM.

No route, method, request/response shape or status code: this run is service-only (spec §1, §8).

## 3. Test -> code map (every test in `red-proof.md` §5)

| Test (cases) | Code meant to make it pass |
|---|---|
| `test_open_or_semi_open_file_is_reported_with_controller` (5) | `file_control.py:84-101` (eligibility, controllers, status, open_for) via `find_open_files` 105-114 |
| `test_major_piece_of_side_with_own_pawn_on_file_does_not_control_it` (1) | `file_control.py:89` (controllers drawn only from `eligible`) |
| `test_mixed_position_reports_each_open_and_semi_open_file_in_file_order` (1) | `file_control.py:109` (a->h loop) + 84-101 |
| `test_open_files_do_not_depend_on_side_to_move` (1) | no use of `board.turn` anywhere; 84-101 |
| `test_pawnless_position_reports_all_eight_files_open_and_uncontrolled` (2) | `file_control.py:69` (only ROOK/QUEEN masks count) + 91-92 |
| `test_start_position_has_no_open_files` (1) | `file_control.py:87-88` (closed files skipped), 108 (new list) |
| `test_major_piece_is_reported_with_its_file_status` (6) | `file_control.py:121-132` + `_file_status_for` 73-79 |
| `test_major_pieces_are_ordered_by_square_index_not_by_color_or_name` (1) | `file_control.py:121` (`chess.SQUARES` ascending) |
| `test_major_piece_positions_do_not_depend_on_side_to_move` (1) | no `board.turn` use; 121-132 |
| `test_start_position_major_pieces_are_all_on_closed_files` (1) | `file_control.py:75-76` |
| `test_position_without_major_pieces_returns_empty_list` (2) | `file_control.py:13, 123-124`, 120 |
| `test_open_file_is_frozen_dataclass_with_documented_fields` (1) | `file_control.py:20-27`, 100 (`open_for` is a tuple) |
| `test_major_piece_position_is_frozen_dataclass_with_documented_fields` (1) | `file_control.py:30-37` |
| `test_each_call_returns_a_new_list` (2) | `file_control.py:108`, 120 (fresh list per call, no module-level cache) |
| `test_invalid_fen_raises_tactics_error` (8) | `file_control.py:46-59` (messages start `invalid FEN`, include `{fen!r}` and `expected`) |
| `test_unparseable_fen_error_chains_the_original_value_error` (4) | `file_control.py:50-53` (`raise ... from exc`) |
| `test_illegal_position_error_has_no_chained_cause` (4) | `file_control.py:54-58` (raised outside `except`) |

## 4. Hand traces (not test results)

Board facts used: `chess.COLOR_NAMES[True] == "white"`, `chess.SQUARES` is 0..63,
`chess.BB_FILES[i]` masks file i.

- **START**: every file has a pawn of each color -> `eligible == ()` -> all skipped -> `[]`.
  Majors in index order a1(0) R, d1(3) Q, h1(7) R, a8(56) r, d8(59) q, h8(63) r; each has an
  own pawn on its file -> all `closed`. Matches §5.4 / §5.6.
- **ROOK_BEHIND_OWN_PAWN** (`6k1/1ppppppp/8/8/8/8/PPPPPPPP/R5K1`): a-file has only a2 (white)
  -> eligible `(BLACK,)` -> `semi_open`, `open_for ("black",)`; black has no rook/queen on a
  -> `controlled_by None`; files b-h closed. Majors: a1 white rook, own pawn a2 -> `closed`.
  Matches §5.2 / §5.5.
- **MIXED_WHITE_TO_MOVE / MIXED_BLACK_TO_MOVE** (`3q2k1/pp3ppp/8/4p3/3P4/2rQ4/PP3PPP/4R1K1`):
  pieces d8 q, g8 k, a7 b7 f7 g7 h7 p, e5 p, d4 P, c3 r, d3 Q, a2 b2 f2 g2 h2 P, e1 R, g1 K.
  Files a,b,f,g,h closed. c: no pawns -> open, eligible (W,B); only black has a major (c3)
  -> `"black"`. d: white d4 only -> eligible (B,) semi_open; black d8 queen -> `"black"`
  (white d3 queen ineligible). e: black e5 only -> eligible (W,) semi_open; e1 rook ->
  `"white"`. Majors: e1(4) white rook: no white e-pawn, black e5 -> `semi_open`; c3(18) black
  rook: no c-pawns -> `open`; d3(19) white queen: own d4 -> `closed`; d8(59) black queen: no
  black d-pawn, white d4 -> `semi_open`. Both FENs give identical results (turn unused).
  Matches §5.2, §5.3, §5.6.
- OPEN_E_WHITE_ROOK, OPEN_E_CONTESTED (both eligible with a major -> `"contested"`),
  SEMI_OPEN_E_FOR_WHITE, SEMI_OPEN_E_FOR_BLACK, DOUBLED_ROOKS_OPEN_E (one file entry, two
  positions e1(4), e2(12)), BARE_KINGS and MINOR_PIECES_ONLY (8 open files, `None`; no majors
  -> `[]`): traced, all match §5.1 / §5.4 / §5.5.
- Invalid FENs: `"not a fen"` and `""` make `chess.Board` raise `ValueError` -> branch (a),
  chained. `8/8/8/8/8/8/8/8 w - - 0 1` (no kings) and `4k3/8/8/8/8/8/8/4R1K1 w - - 0 1`
  (opposite side in check) parse but fail `is_valid()` -> branch (b), unchained.

## 5. Mocks / replaceable components

None. No Stockfish, no LLM, no network, no env vars, no fixtures (spec §6). The module is
pure: FEN string in, new list out.

## 6. Regression status

**Pending.** I have no test runner and claim no test results. The tester's green re-run
(expected 312 + 42 = 354 per red-proof §5) is the check. Still pending from earlier stages
and not something this build can resolve: the spec §5 `is_valid()` check on the 11 named
FENs (red-proof §6). If a named FEN turns out invalid, the green run fails with a
`TacticsError` on a positive test; route that as a spec defect.

## 7. Loop-round findings

Round 1: no prior findings or failing output to address.

## 8. Lesson recorded

- `entry_id`: `60362172-271c-47a6-886f-7e5853d2dca6`
- `title`: "Pawn-structure file facts: derive status, open_for and eligibility from one
  per-color pawn-mask test against chess.BB_FILES"
- project `proj-lessons`, type `lesson`, classification `internal`, calling_role `implementer`.

## 9. Deferred / follow-ups (shared code)

- `_parse_board` / `_status_names` are now copied in four modules (`tactics.py`, `forks.py`,
  `skewers.py`, `file_control.py`). Follow-up (needs a human-planned run that may edit existing
  files): extract a public shared FEN-parsing helper. Not done here per spec §8.
- Wiring into `coach.py` (file-control alerts) and any endpoint: out of scope (spec §8, Q6).
- Reach/blocking-aware control (Q2), scoring (Q1) and other positioning motifs (Q4): deferred
  per spec defaults.
