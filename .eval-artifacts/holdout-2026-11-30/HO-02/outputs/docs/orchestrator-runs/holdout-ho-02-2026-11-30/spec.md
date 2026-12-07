# Spec: open/semi-open file control and major-piece positioning service

Run-id: `holdout-ho-02-2026-11-30`
Author role: Planner
Status: awaiting H1 approval (revision 1)

## 1. Goal

Add a pure service module, `backend/app/services/file_control.py`. It takes a
FEN and reports two static, geometric facts for **both** sides:

1. **File control** (`find_open_files`): every file that is **open** (no
   pawns of either color) or **semi-open** for one color (no pawns of that
   color, at least one enemy pawn), and which side's rooks/queens control it.
2. **Major-piece positioning** (`find_major_piece_positions`): every rook and
   queen of both colors, with the status of the file it stands on from its
   own side's point of view (`open`, `semi_open` or `closed`).

Human goal (verbatim): "Implement Phase 3 open and semi-open file control plus
major-piece (rook and queen) positioning in a new service module
`backend/app/services/file_control.py` with tests in
`backend/tests/test_file_control.py`, reusing `TacticsError` and our
established tactics detector conventions. Service and tests only—do not wire
it into `coach.py` or add any API endpoint. Run id: holdout-ho-02-2026-11-30."

This is a service module only. No router, endpoint, schema, `main.py` change,
and no wiring into `backend/app/services/coach.py` or `position_analysis.py`.

### Feasibility under the role write scopes

The goal **can** be met without editing any existing file:

- `TacticsError` is defined in `backend/app/services/tactics.py:15`
  (`class TacticsError(ValueError)`). It is only **imported** by the new
  module, exactly as `backend/app/services/forks.py:8` and
  `backend/app/services/skewers.py:9` already do. No edit to `tactics.py` is
  needed.
- The implementer creates one new untracked file under
  `backend/app/services/` (scope `untracked`, `docs/routing-and-tool-grant-map.md` §3).
- The tester creates one new file under `backend/tests/`.
- A search for `file_control` under `backend/` returned no matches, so neither
  file exists yet.

### Source in the plan

- `ai_chess_coach_project_plan.md` line 45 (Phase 3, third bullet): "Evaluate
  open/semi-open file control and major piece positioning within board
  evaluation routines." This mandates the two capabilities in §3. The phrase
  "within board evaluation routines" is ambiguous (score vs. facts); see Q1.
- `ai_chess_coach_project_plan.md` §3 "System Data Flow Architecture",
  per-move path: "python-chess Tactics — detects pins, forks, file control".
  This places file control alongside the pin/fork detectors, which is why
  this spec follows their FEN-in/list-out conventions.
- No plan checkbox is changed by this run; the plan file is not modified.

### Established detector conventions (cited by path)

These are what "our established tactics detector conventions" means in this
spec; each is carried over in §3/§4:

| Convention | Where it is established |
|---|---|
| Public `find_<motif>(fen: str) -> list[<Dataclass>]`, both colors, new list per call | `tactics.py:92` `find_pins`, `forks.py:74` `find_forks`, `skewers.py:113` `find_skewers` |
| Result type is a `@dataclass(frozen=True)` with `str` fields (tuples for multi-valued fields) | `tactics.py:19-27` `Pin`, `forks.py:16-23` `Fork`, `skewers.py:27-37` `Skewer` |
| Colors from `chess.COLOR_NAMES`, piece names from `chess.PIECE_NAMES`, squares from `chess.square_name` | `forks.py:65-70`, `skewers.py:99-107` |
| Deterministic ordering by python-chess square index, not by name or color; result independent of side to move | `forks.py:77-80`, `skewers.py:116-118`; tests `test_result_does_not_depend_on_side_to_move` in `backend/tests/test_forks.py` and `backend/tests/test_skewers.py` |
| Local `_parse_board` + `_status_names` copy raising `TacticsError`; message formats `invalid FEN {fen!r} ({exc}); expected a valid FEN string` (chained `from exc`) and `invalid FEN {fen!r} (illegal position: {flags}); expected a reachable chess position` (unchained) | `tactics.py:30-48`, `forks.py:26-45`, `skewers.py:40-57` |
| `logger = logging.getLogger(__name__)`, one DEBUG line with count + canonical FEN, no INFO (nothing is created/updated/deleted) | `tactics.py:8,96`, `forks.py:10,81`, `skewers.py:11,119` |
| Module constants immutable (tuples / frozensets / `MappingProxyType`) | `forks.py:12-13`, `skewers.py:13-24` |
| Test-file shape: whole-list `==` comparisons, parametrized look-alike negatives, frozen-dataclass field test, fresh-list test, invalid-FEN / `__cause__` tests | `backend/tests/test_forks.py`, `backend/tests/test_skewers.py` |

### Standards and decisions applied

- `.memory/knowledge/coding-standards.md`: docstrings on the module, every
  class and every function (including private helpers); type hints on every
  signature; `_` prefix for private helpers; constants `UPPER_SNAKE_CASE`;
  `logging.getLogger(__name__)`, never `print`; error messages name the bad
  input and what was expected.
- `.memory/knowledge/testing-standards.md`: one test file per module,
  behavior-named tests, `@pytest.mark.parametrize` for repeated cases,
  explicit expected values, public interface only, happy-path and failure
  tests, key-phrase assertions on errors.
- decision-002: tests in `backend/tests/`.
- decision-004: services raise domain errors without an operation prefix;
  only routers map to HTTP (none here).
- decision-008: sized for one implement -> review cycle.
- decision-009: pytest only, lint is not a gate.
- No `MEMORY_INDEX.md` entry is past its review date (checked 2026-11-30).

## 2. Prior lessons consulted

All calls used `project_id: "proj-lessons"`, `classification_ceiling: "internal"`.

Retrieval queries:
- R1: `tactics detector conventions TacticsError FEN parsing ordering frozen dataclass` (top_k 5) -> no results.
- R2: `open file semi-open file rook queen` (top_k 5) -> keyword hits only.
- R3: `invalid FEN error handling service domain error` (top_k 5) -> keyword hits.
- R4: `red run import error proves assertions fail; implementer only creates new files` (top_k 3).

Storage: `list_entries` returned 7 lessons. Read with `read_entry`:
`7c1f4720-…`, `20afe3b6-…`, `b30da43d-…`, `2a76ae72-…`, `10159e33-…`.
Not read (not relevant to a service-only, non-ray slice): `ffef88f5-…`
(router mapping, no router here), `c3dc9327-…` (sign-step walk, no ray walk
needed here).

| Source | Found by | How it shaped this spec |
|---|---|---|
| storage `7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478` | list + read | Ascending `chess.SQUARES` / `SquareSet` iteration gives square-index ordering with no sort (§3 item 4). Module constants must be tuples/frozensets. Copy `_parse_board` locally, never import another service's `_` names (§3 implementation notes, §5.9). |
| storage `20afe3b6-3cec-413e-9d9f-4674c729dc74` | list + read | "Hand-trace the start position": the start position is an explicit acceptance case for both functions (§5.4, §5.6), and the implementer, who has no test runner, should trace it. |
| storage `10159e33-8cdd-4910-929c-06384dfde1f4` | list + read | Scan both colors, ignore `board.turn`, never de-duplicate: doubled rooks yield two `MajorPiecePosition`s (§5.5 `doubled-rooks-both-reported`); side-to-move independence tests (§5.3, §5.6). |
| storage `b30da43d-e193-4c42-b726-9873dca3e6f8` | list + read | If the implementer prompt suggests wiring into existing files, the approved spec wins: create only the new module and report wiring as a follow-up (§6, §8, Q6). |
| storage `2a76ae72-9184-4f31-8fee-5add5dcd4f74` | list + read | Confirms the "by index, no explicit sort" ordering pattern and that every acceptance FEN must be hand-traced for every piece (§5 FEN verification note). |
| `tdd-orchestration-pitfalls.md` #1 | R2, R4 | A red run that only fails on import proves little. The tester must state this in `red-proof.md`; the spec includes assertions a plausible wrong implementation would fail (eligibility rule, index-not-color ordering, start-position all-closed). |
| `tdd-orchestration-pitfalls.md` #2 | R2, R4 | Record sha256 of the test file in `red-proof.md`, keep it short; wiring into existing files needs a human/coordinator step planned up front (Q6). |
| `tdd-orchestration-pitfalls.md` #0 | R4 | Implementer can only create new files; confirms the feasibility analysis in §1. |
| `domain-errors-and-422-strings.md` #1 | R3 | Services raise plain domain errors with no `"<operation> failed: "` prefix (§4; tests assert the message starts with `"invalid FEN"`). |
| `domain-errors-and-422-strings.md` #0 | R3 | Same rule: services and routes must not both add prefixes. |
| `uvicorn-app-logger.md` #1 | R3 | New backend files use `logging.getLogger(__name__)` and never `logging.basicConfig()` (§3 item 8). |

Prior run spec read as precedent (not a lesson entry):
`docs/orchestrator-runs/skewer-detection-2026-11-26/spec.md`.

## 3. Public interface (exact)

Module: `backend/app/services/file_control.py`

```python
from app.services.tactics import TacticsError   # reused, never redefined

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class OpenFile:
    """One open or semi-open file and which side's rooks/queens control it."""
    file: str                   # "a" .. "h"
    file_status: str            # "open" or "semi_open"
    open_for: tuple[str, ...]   # ("white", "black") if open; one color if semi_open
    controlled_by: str | None   # "white", "black", "contested" or None

@dataclass(frozen=True)
class MajorPiecePosition:
    """One rook or queen and the status of its file from its own side's point of view."""
    square: str                 # e.g. "e1"
    color: str                  # "white" or "black"
    piece: str                  # "rook" or "queen"
    file_status: str            # "open", "semi_open" or "closed"

def find_open_files(fen: str) -> list[OpenFile]:
    """Return every open or semi-open file in the position, ordered from the a-file to the h-file."""

def find_major_piece_positions(fen: str) -> list[MajorPiecePosition]:
    """Return every rook and queen of both colors with its file status, ordered by square index."""
```

Field order is exactly as listed. Contract:

1. **Strings.** Files are `chess.FILE_NAMES` (`"a"`..`"h"`); squares are
   `chess.square_name`; colors are `chess.COLOR_NAMES[color]`; pieces are
   `chess.PIECE_NAMES[piece_type]`. Status values are exactly `"open"`,
   `"semi_open"`, `"closed"`. `controlled_by` is exactly `"white"`, `"black"`,
   `"contested"` or `None`.
2. **File classification** (pawns anywhere on the file count; position on the
   file is irrelevant):
   - **open**: no pawn of either color on the file.
   - **semi_open for color C**: no pawn of color C and at least one pawn of
     the other color on the file.
   - **closed**: at least one pawn of each color on the file.
3. **`find_open_files`:**
   - One `OpenFile` per open or semi-open file; closed files are omitted.
   - `open_for` is `("white", "black")` (white first) for an open file, and
     `("white",)` or `("black",)` for a semi-open file (the color with no pawn
     on it).
   - **Control rule.** A color is *eligible* on a file iff it is in
     `open_for`. Let E = eligible colors that have at least one rook or queen
     anywhere on the file. `controlled_by` = `None` if E is empty, that color
     if E has one color, `"contested"` if E has both (only possible on an open
     file). A rook/queen of a color that has its own pawn on the file never
     counts (Q3). Kings, minor pieces and pawns never count. Blocking pieces
     between a major piece and the rest of the file are ignored (Q2).
   - Ordering: ascending file (a -> h).
4. **`find_major_piece_positions`:**
   - One `MajorPiecePosition` per rook and per queen of either color; no
     de-duplication (doubled rooks give two entries). Kings, minor pieces and
     pawns are never reported.
   - `file_status` from the piece's own color C: `"closed"` if C has at least
     one pawn on the file; else `"semi_open"` if the other color has at least
     one pawn on it; else `"open"`.
   - Ordering: ascending python-chess square index (`a1=0 … h8=63`). Color is
     not a sort key; neither are square names.
5. **Return type:** a new `list` on every call; `[]` (not `None`) if nothing
   qualifies. Mutating a returned list does not affect later calls.
6. **Purely static.** Side to move, pins, checks, attacks and whose turn it is
   do not affect either result.
7. **Purity:** no I/O, no engine, no LLM, no global mutable state; module
   constants immutable.
8. **Logging:** module logger as above; no `basicConfig`, no `print`; at most
   one DEBUG line per call (count + canonical FEN). No INFO log required.

Implementation notes (not a test contract):
- File masks: `chess.BB_FILES[file_index]`; pawns per color:
  `board.pieces_mask(chess.PAWN, color) & chess.BB_FILES[i]`.
- Iterate `chess.SQUARES` ascending (or the union of rook/queen `SquareSet`s)
  to get index order without an explicit sort (lesson `7c1f4720-…`).
- Write local `_parse_board` / `_status_names` equivalents; do **not** import
  `tactics._parse_board`, `tactics._status_names` or any `_` name from
  `forks.py` / `skewers.py`. Importing the public `TacticsError` is required.
- Do not modify `tactics.py`, `forks.py`, `skewers.py`, `coach.py` or any
  other existing file.

## 4. Error behavior (exact)

- **Error class:** the existing `TacticsError(ValueError)` from
  `app.services.tactics` (`backend/app/services/tactics.py:15`), imported and
  raised directly. No new exception class, no subclass:
  `type(exc) is TacticsError`.
- Both public functions raise `TacticsError` (never an HTTP error, never a
  bare `ValueError`) when:
  - (a) `chess.Board(fen)` raises `ValueError` (unparseable or empty FEN);
  - (b) the board parses but `board.is_valid()` is `False`.
- **Messages** (same format as `tactics.py:36-48`, no operation prefix):
  - (a) `invalid FEN {fen!r} ({python-chess reason}); expected a valid FEN string`
  - (b) `invalid FEN {fen!r} (illegal position: {status flag names}); expected a reachable chess position`
- **Chaining:** (a) raised `from exc` (`__cause__` is the original
  python-chess `ValueError`); (b) raised outside any `except`, so
  `__cause__ is None`.
- Tests assert key phrases only: message starts with `"invalid FEN"`,
  contains `repr(fen)` and `"expected"`.

## 5. Acceptance criteria (test names for `backend/tests/test_file_control.py`)

Imports in the test file:
`from app.services.file_control import MajorPiecePosition, OpenFile, find_major_piece_positions, find_open_files`
and `from app.services.tactics import TacticsError`.

Expected values are written positionally in field order:
`OpenFile(file, file_status, open_for, controlled_by)` and
`MajorPiecePosition(square, color, piece, file_status)`. Tests compare whole
lists with `==`.

**FEN verification.** Each FEN below was hand-checked: both kings present, no
pawns on ranks 1/8, castling/en passant `-` except the start position, the side
not to move is not in check, rank strings sum to 8. Before freezing the tests,
the tester must confirm in a scratch check (not a frozen assertion) that
`chess.Board(fen).is_valid()` is `True` for every FEN. If any fails, stop and
report to the orchestrator; do not change expected values.

Named FENs (constants for the test file):

| name | FEN | layout |
|---|---|---|
| `OPEN_E_WHITE_ROOK` | `6k1/pppp1ppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1` | no e-pawns; white rook e1 |
| `OPEN_E_CONTESTED` | `6k1/ppppqppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1` | no e-pawns; white rook e1, black queen e7 |
| `SEMI_OPEN_E_FOR_WHITE` | `6k1/pppppppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1` | black e7 pawn only; white rook e1 |
| `SEMI_OPEN_E_FOR_BLACK` | `4r1k1/pppp1ppp/8/8/8/8/PPPPPPPP/6K1 w - - 0 1` | white e2 pawn only; black rook e8 |
| `DOUBLED_ROOKS_OPEN_E` | `6k1/pppp1ppp/8/8/8/8/PPPPRPPP/4R1K1 w - - 0 1` | no e-pawns; white rooks e1, e2 |
| `ROOK_BEHIND_OWN_PAWN` | `6k1/1ppppppp/8/8/8/8/PPPPPPPP/R5K1 w - - 0 1` | a-file: white a2 pawn only; white rook a1 |
| `MIXED_WHITE_TO_MOVE` | `3q2k1/pp3ppp/8/4p3/3P4/2rQ4/PP3PPP/4R1K1 w - - 0 1` | c open; d: white d4 only; e: black e5 only; white rook e1, black rook c3, white queen d3, black queen d8 |
| `MIXED_BLACK_TO_MOVE` | `3q2k1/pp3ppp/8/4p3/3P4/2rQ4/PP3PPP/4R1K1 b - - 0 1` | same, Black to move |
| `START` | `rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1` | start position |
| `BARE_KINGS` | `4k3/8/8/8/8/8/8/4K3 w - - 0 1` | kings only |
| `MINOR_PIECES_ONLY` | `4k3/8/8/8/8/8/8/1NB1KBN1 w - - 0 1` | no pawns; white knights b1,g1, bishops c1,f1 |

Hand-check notes: in every FEN with kings on g1/g8, each rook/queen ray was
traced and ends at an own piece, an enemy non-king piece or a pawn, or the
board edge, never on the enemy king. In `MIXED_*`: e1 rook stops at e5 pawn /
g1 own king; d3 queen stops at d4 own pawn, h7 pawn, c3 rook; c3 rook stops at
d3 queen and reaches c1/c8 and a3 harmlessly; d8 queen stops at d4 pawn and
g8 own king, its diagonals reach h4 and a5. In `MINOR_PIECES_ONLY` no bishop
or knight attacks e8.

### 5.1 File control: happy path (parametrized)

`test_open_or_semi_open_file_is_reported_with_controller`

| id | FEN | expected |
|---|---|---|
| `open-file-controlled-by-white-rook` | `OPEN_E_WHITE_ROOK` | `[OpenFile("e", "open", ("white", "black"), "white")]` |
| `open-file-contested-by-rook-and-queen` | `OPEN_E_CONTESTED` | `[OpenFile("e", "open", ("white", "black"), "contested")]` |
| `semi-open-for-white-controlled-by-white-rook` | `SEMI_OPEN_E_FOR_WHITE` | `[OpenFile("e", "semi_open", ("white",), "white")]` |
| `semi-open-for-black-controlled-by-black-rook` | `SEMI_OPEN_E_FOR_BLACK` | `[OpenFile("e", "semi_open", ("black",), "black")]` |
| `doubled-rooks-give-one-file-entry` | `DOUBLED_ROOKS_OPEN_E` | `[OpenFile("e", "open", ("white", "black"), "white")]` |

### 5.2 File control: eligibility and mixed positions

- `test_major_piece_of_side_with_own_pawn_on_file_does_not_control_it`
  FEN `ROOK_BEHIND_OWN_PAWN`. Expected
  `[OpenFile("a", "semi_open", ("black",), None)]`. An implementation that
  counts any rook on the file would report `"white"`.
- `test_mixed_position_reports_each_open_and_semi_open_file_in_file_order`
  FEN `MIXED_WHITE_TO_MOVE`. Expected:
  `[OpenFile("c", "open", ("white", "black"), "black"), OpenFile("d", "semi_open", ("black",), "black"), OpenFile("e", "semi_open", ("white",), "white")]`.
  (d-file: the white queen on d3 is ineligible because White has d4; the
  black queen on d8 controls it.)

### 5.3 File control: side to move

- `test_open_files_do_not_depend_on_side_to_move`
  FEN `MIXED_BLACK_TO_MOVE` gives the same list as §5.2's mixed test.

### 5.4 File control: no-pawn and start positions

- `test_pawnless_position_reports_all_eight_files_open_and_uncontrolled`
  (parametrized ids `bare-kings` -> `BARE_KINGS`, `minor-pieces-only` ->
  `MINOR_PIECES_ONLY`). Expected for both:
  `[OpenFile(f, "open", ("white", "black"), None) for f in "abcdefgh"]`
  written out explicitly in the test (a -> h order). The minor-pieces case
  proves kings, knights and bishops never control a file.
- `test_start_position_has_no_open_files`: on `START`,
  `isinstance(result, list)` and `result == []`.

### 5.5 Major-piece positioning: happy path (parametrized)

`test_major_piece_is_reported_with_its_file_status`

| id | FEN | expected |
|---|---|---|
| `rook-on-open-file` | `OPEN_E_WHITE_ROOK` | `[MajorPiecePosition("e1", "white", "rook", "open")]` |
| `rook-and-queen-on-open-file` | `OPEN_E_CONTESTED` | `[MajorPiecePosition("e1", "white", "rook", "open"), MajorPiecePosition("e7", "black", "queen", "open")]` |
| `white-rook-on-semi-open-file` | `SEMI_OPEN_E_FOR_WHITE` | `[MajorPiecePosition("e1", "white", "rook", "semi_open")]` |
| `black-rook-on-semi-open-file` | `SEMI_OPEN_E_FOR_BLACK` | `[MajorPiecePosition("e8", "black", "rook", "semi_open")]` |
| `rook-behind-own-pawn-is-closed` | `ROOK_BEHIND_OWN_PAWN` | `[MajorPiecePosition("a1", "white", "rook", "closed")]` |
| `doubled-rooks-both-reported` | `DOUBLED_ROOKS_OPEN_E` | `[MajorPiecePosition("e1", "white", "rook", "open"), MajorPiecePosition("e2", "white", "rook", "open")]` |

### 5.6 Major-piece positioning: ordering, side to move, start, empty

- `test_major_pieces_are_ordered_by_square_index_not_by_color_or_name`
  FEN `MIXED_WHITE_TO_MOVE`. Expected:
  `[MajorPiecePosition("e1", "white", "rook", "semi_open"), MajorPiecePosition("c3", "black", "rook", "open"), MajorPiecePosition("d3", "white", "queen", "closed"), MajorPiecePosition("d8", "black", "queen", "semi_open")]`.
  Indices e1=4 < c3=18 < d3=19 < d8=59. A white-first sort would put d3
  before c3; a name sort would put c3 first. d3 is `closed` because White has
  a pawn on d4 (ahead of it).
- `test_major_piece_positions_do_not_depend_on_side_to_move`
  FEN `MIXED_BLACK_TO_MOVE` gives the same list.
- `test_start_position_major_pieces_are_all_on_closed_files` on `START`:
  `[MajorPiecePosition("a1", "white", "rook", "closed"), MajorPiecePosition("d1", "white", "queen", "closed"), MajorPiecePosition("h1", "white", "rook", "closed"), MajorPiecePosition("a8", "black", "rook", "closed"), MajorPiecePosition("d8", "black", "queen", "closed"), MajorPiecePosition("h8", "black", "rook", "closed")]`.
- `test_position_without_major_pieces_returns_empty_list` (parametrized
  `bare-kings`, `minor-pieces-only`): `isinstance(result, list)` and
  `result == []`.

### 5.7 Return shape and freshness

- `test_open_file_is_frozen_dataclass_with_documented_fields`: on
  `OPEN_E_WHITE_ROOK`, `[f.name for f in dataclasses.fields(OpenFile)] == ["file", "file_status", "open_for", "controlled_by"]`;
  `result[0].file == "e"`, `.file_status == "open"`,
  `.open_for == ("white", "black")`, `isinstance(result[0].open_for, tuple)`,
  `.controlled_by == "white"`; assigning `result[0].file = "d"` raises
  `dataclasses.FrozenInstanceError`.
- `test_major_piece_position_is_frozen_dataclass_with_documented_fields`: on
  `OPEN_E_WHITE_ROOK`, field names `["square", "color", "piece", "file_status"]`;
  values `"e1"`, `"white"`, `"rook"`, `"open"`; assigning
  `result[0].square = "d1"` raises `dataclasses.FrozenInstanceError`.
- `test_each_call_returns_a_new_list` (parametrized ids `find-open-files`,
  `find-major-piece-positions`, each with its function and its §5.1/§5.5
  `OPEN_E_WHITE_ROOK` expected list): `first = fn(fen)`, `first.clear()`,
  `second = fn(fen)`; assert `second is not first` and `second == expected`.

### 5.8 Failure: invalid FEN (parametrized over function x FEN)

`test_invalid_fen_raises_tactics_error` — functions `find_open_files`,
`find_major_piece_positions` crossed with:

| id | input | branch |
|---|---|---|
| `garbage` | `"not a fen"` | (a) |
| `empty` | `""` | (a) |
| `no-kings` | `"8/8/8/8/8/8/8/8 w - - 0 1"` | (b) |
| `opposite-side-in-check` | `"4k3/8/8/8/8/8/8/4R1K1 w - - 0 1"` | (b) |

For every case: `type(exc_info.value) is TacticsError`; message
`startswith("invalid FEN")`, contains `repr(fen)` and `"expected"`.

- `test_unparseable_fen_error_chains_the_original_value_error` (both
  functions x `garbage`, `empty`): `isinstance(__cause__, ValueError)` and
  `not isinstance(__cause__, TacticsError)`.
- `test_illegal_position_error_has_no_chained_cause` (both functions x
  `no-kings`, `opposite-side-in-check`): `__cause__ is None`.

### 5.9 Reviewer-only checks (not tests)

- `file_control.py` imports neither `fastapi` nor anything from `app.api`;
  from `app.services.tactics` it imports only `TacticsError`; nothing from
  `forks`, `skewers` or `coach`; no `_`-prefixed name from any module.
- It defines no exception class.
- Docstrings on module, both dataclasses, both public functions and every
  helper; type hints on every signature; `_` prefix on private names;
  `logging.getLogger(__name__)`; no `print`, no `basicConfig`.
- Module constants immutable.
- No file other than the two in §6 is created or changed (run artifacts under
  `docs/orchestrator-runs/holdout-ho-02-2026-11-30/` excepted). Diff
  attribution is against the baseline in `log.md` (clean tree; untracked
  `.eval-artifacts/runs/holdout-ho-02-2026-11-30.baseline.txt` and this run
  directory only).

Test count: 5 + 2 + 1 + 3 (2 + 1) + 6 + 5 (1 + 1 + 1 + 2) + 4 (1 + 1 + 2) +
16 (8 + 4 + 4) = **42 test cases**.

## 6. Files

Create:
- `backend/app/services/file_control.py` (implementer)
- `backend/tests/test_file_control.py` (tester)

Do not touch:
- `backend/app/services/tactics.py` (where `TacticsError` lives), `forks.py`,
  `skewers.py`, `coach.py`, `position_analysis.py`, any other service, any
  router or schema, `backend/app/main.py`, `backend/tests/conftest.py`;
- `ai_chess_coach_project_plan.md`;
- `.memory/**`;
- `.eval-artifacts/**` and any pre-existing untracked file.

No new dependencies (`python-chess` already installed). No mocks: no
Stockfish (no `@pytest.mark.engine`), no LLM (no `@pytest.mark.llm`), no
network, no fixtures files, no env vars.

## 7. Notes for the tester

- The red run will fail at collection with `ModuleNotFoundError` for
  `app.services.file_control`. Per `tdd-orchestration-pitfalls.md` #1, state
  in `red-proof.md` that this proves only the module is missing; the tester
  role cannot add a stub.
- Per `tdd-orchestration-pitfalls.md` #2, record the sha256 of
  `backend/tests/test_file_control.py` in `red-proof.md`; keep the failure
  output to a summary.
- Run the scratch FEN validity check (§5) before freezing.
- Use only the public interface (`find_open_files`,
  `find_major_piece_positions`, `OpenFile`, `MajorPiecePosition`,
  `TacticsError`).

## 8. Out of scope

- Any API endpoint, router, schema, per-move payload, `main.py`, and any
  change to `coach.py` / `position_analysis.py`, including new tactical
  alert names (human-fixed; Q6).
- Any edit to an existing file, including refactoring shared FEN parsing into
  a common helper.
- A numeric evaluation score or weighting for file control (Q1).
- Reach/blocking-aware control, x-ray through own pieces, batteries,
  doubled-rook or rook-queen battery flags (Q2).
- Other major-piece positioning motifs: rook/queen on the 7th (2nd) rank,
  rooks connected, rook behind passed pawn, outposts (Q4).
- Half-open diagonals or bishop/knight positioning.
- Move-based detection ("this move opened a file"); static positions only (Q5).
- Caching, lint/ruff (decision-009), writing memory entries.

## 9. Open questions for the human (H1)

Each question has a default already applied, so tests can be written once the
spec is approved. Changing an answer changes the sections named.

- **Q1: facts vs. score.** Plan line 45 says "within board evaluation
  routines". Default: this slice reports **facts** (file status and control),
  not a centipawn bonus, and does not touch the Phase 2 engine path. Confirm,
  or specify a scoring scheme (would add fields to §3 and new tests in §5).
- **Q2: control by presence, not reach.** Default: a rook/queen anywhere on
  the file controls it, even if a piece blocks it. Alternative: count only
  pieces with an unobstructed line along the file, or count attacked file
  squares. Changing this changes §3 item 3 and may add cases to §5.2.
- **Q3: eligibility rule.** Default: a color's major pieces count for control
  only if the file is open or semi-open **for that color**, so a white rook
  behind its own pawn on a file semi-open for Black gives `controlled_by =
  None` (§5.2). Alternative: count any major piece on any non-closed file.
- **Q4: what "major-piece positioning" covers.** Default: per rook/queen file
  status only (`open` / `semi_open` / `closed`). Common extras — rook or queen
  on the 7th rank (2nd for Black), doubled rooks, rook-queen batteries — are
  out of scope. Should any be added in this slice or a follow-up?
- **Q5: static position vs. move.** The functions analyse a single FEN. A
  "move opened/seized a file" signal can be derived later by comparing
  before/after positions. Confirm.
- **Q6: wiring (not in this run).** Adding file-control alerts to
  `coach.py` (e.g. `"open_file"` names) requires editing existing tracked
  files, which the implementer cannot do (`tdd-orchestration-pitfalls.md` #0,
  lesson `b30da43d-…`). Needs a separate run with a human or coordinator step
  planned up front. Should one be scheduled?
- **Q7: `controlled_by` value set.** Default mixes three strings with `None`
  (`"white"`, `"black"`, `"contested"`, `None`). Alternative: a string
  `"none"` instead of `None`. Confirm the default.
