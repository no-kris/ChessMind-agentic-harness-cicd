# Spec: skewer detection service

Run-id: `skewer-detection-2026-11-26`
Author role: Planner
Status: awaiting H1 approval (revision 1)

## 1. Goal

Add a pure service module, `backend/app/services/skewers.py`. It takes a FEN
and returns every **skewer** for **both** sides. A skewer is an enemy bishop,
rook or queen whose line hits a more valuable enemy piece first (the
**front**) with a less valuable piece of the same color directly behind it
(the **rear**). If the front piece moves off the line, the rear piece is
exposed. Each skewer reports the skewering piece (square, color, type), the
front piece (square, type) and the rear piece (square, type).

Human goal (verbatim): "Add a skewer detector service in a new module
`backend/app/services/skewers.py` with tests in `backend/tests/test_skewers.py`,
following the existing pin/fork detector conventions in
`backend/app/services/tactics.py` and `backend/app/services/forks.py` (reuse
`TacticsError`, deterministic ordering). Service and tests only — do not wire
it into `coach.py` or any API endpoint."

This is a service module only. There is no router, endpoint, schema,
`main.py` change, and no wiring into `coach.py` or `position_analysis.py`.

### Source in the plan

`ai_chess_coach_project_plan.md` does **not** mention skewers. A search for
"skewer" across the repo matched only this run's `log.md`. The nearest plan
text is line 100 ("python-chess Tactics — detects pins, forks, file control").
The contract therefore comes from the human goal and the existing conventions
in `tactics.py` and `forks.py`, not from a plan line. No plan checkbox is
affected, and plan files are not modified. See Q6.

### Standards and decisions applied

- `.memory/knowledge/coding-standards.md`: docstrings on the module, every
  class and every function (including private helpers). Type hints on every
  signature. `logger = logging.getLogger(__name__)` and no `print`. `_` prefix
  for private helpers. `UPPER_SNAKE_CASE` constants (`_UPPER_SNAKE_CASE` if
  private). Error messages name the bad input and what was expected. A future
  router names the operation, not the service (decision-004).
- `.memory/knowledge/testing-standards.md`: one test file per module,
  behavior-named tests, `@pytest.mark.parametrize` for repeated cases,
  explicit expected values that are not copied from the implementation, the
  public interface only, at least one happy-path and one failure test, and
  key-phrase assertions on error messages.
- decision-002: tests go in `backend/tests/`.
- decision-004: services never import FastAPI. They raise domain errors with
  no operation prefix. A FEN that parses but fails `board.is_valid()` counts
  as an invalid FEN.
- decision-008: this slice is sized for one implement → review cycle.
- decision-009: lint is not a gate. pytest only.

## 2. Prior lessons consulted (mandatory section)

These were retrieved **before** the approach was chosen. Every retrieval call
used `project_id: "proj-lessons"` and `classification_ceiling: "internal"`.
Every hit came back with `retrieval_method: "keyword"` and
`similarity_score: null`.

Queries used:

- R1: `tactics detector service pin fork TacticsError deterministic ordering` (top_k 5)
- R2: `red run import error proves assertions fail; implementer only creates new files` (top_k 5)

Storage: `mcp__storage__list_entries(project_id="proj-lessons")` returned one
entry, `7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478` ("Use chess.Board.attacks and
ascending SquareSet iteration for geometric tactics detectors", lesson,
internal). It was relevant, so it was read with `read_entry`.

| Source | Class. | Found by | How it shaped this spec |
|---|---|---|---|
| storage `7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478` | internal | list + read | `board.attacks(square)` finds the **front** piece: it stops sliders at the first occupied square, matches the line to the slider type, and ignores pins and side to move. Because `attacks()` does not x-ray, the **rear** piece needs a second step (implementation note in section 3). Scanning `chess.SQUARES` in ascending order gives square-index ordering (section 3, items 3–4). Module constants must be tuples or frozensets. Copy private helpers such as FEN parsing locally rather than importing another service's `_` names (section 3 notes, 5.10). |
| `domain-errors-and-422-strings.md` #1 | internal | R1 | Services raise plain domain errors that state only the problem and what was expected. Routers add the `"<operation> failed: "` prefix. Applied in section 4, and 5.8 asserts that there is no `"find skewers failed"` prefix. `TacticsError` is a `ValueError`, so the `KeyError` `exc.args[0]` caveat does not apply. |
| `tdd-orchestration-pitfalls.md` #0 | internal | R1, R2 | A red run that stops on a missing-module import proves little, and wiring into existing files is blocked for the implementer. Wiring is excluded from scope (human-fixed), and the follow-up wiring is raised as Q5 instead of being specified. |
| `tdd-orchestration-pitfalls.md` #1 | internal | R2 | "A red run that only fails to import code does not prove the test logic itself works." Section 7 asks the tester to state this limitation in `red-proof.md`. The spec also includes assertions that a plausible wrong implementation would fail: index-not-name ordering, ordering by skewerer and then front, rear being the *first* piece behind the front, front-color and rear-color checks, strict value comparison, exact `TacticsError` type, `__cause__`, and a fresh list per call. |
| `tdd-orchestration-pitfalls.md` #2 | internal | R2 | Record the sha256 of `test_skewers.py` in `red-proof.md` and keep that file short (section 7). Any future wiring needs a human or coordinator step planned up front (Q5). |
| `uvicorn-app-logger.md` #1 | internal | R2 | "In new backend files, just use `logging.getLogger(__name__)` and avoid `logging.basicConfig()`." Applied in section 3, item 10. |
| `domain-errors-and-422-strings.md` #0 | internal | R2 | Confirms that services and routes must not both add prefixes. Same application as #1. |

Prior run specs read as precedent (these are not lesson-store entries):
`docs/orchestrator-runs/pin-detection-2026-11-17/spec.md` and
`docs/orchestrator-runs/fork-detection-2026-11-23/spec.md`. The fork spec's
tests for the pin-review gaps F1–F4 (index ordering, `__cause__`, look-alike
negatives, fresh list) carry over to 5.3, 5.9, 5.5 and 5.7.

## 3. Public interface (exact)

Module: `backend/app/services/skewers.py`

```python
from app.services.tactics import TacticsError   # reused, never redefined

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class Skewer:
    """One skewer: an enemy slider attacking a valuable piece with a less valuable piece behind it."""
    skewerer_square: str   # e.g. "e1"
    skewerer_color: str    # "white" or "black"
    skewerer_piece: str    # "bishop", "rook" or "queen"
    front_square: str      # first piece on the line, enemy of the skewerer
    front_piece: str       # "rook", "queen" or "king" in practice (see item 6)
    rear_square: str       # first piece behind the front on the same line
    rear_piece: str        # "knight", "bishop", "rook" or "queen"

def find_skewers(fen: str) -> list[Skewer]:
    """Return every skewer for both colors in the position, ordered by skewerer square then front square."""
```

The field order is exactly
`skewerer_square, skewerer_color, skewerer_piece, front_square, front_piece, rear_square, rear_piece`.
The front and rear pieces are always the opposite color of the skewerer, so
there is no separate color field for them.

Contract:

1. **Square format:** lowercase square names as produced by
   `chess.square_name` (`"a1"` to `"h8"`).
2. **Return type:** a new `list[Skewer]` on every call. If there are no
   skewers, the result is `[]` (not `None`). Mutating a returned list does not
   affect later calls.
3. **Ordering (deterministic):** ascending by the python-chess square index of
   `skewerer_square` (`a1=0, b1=1, …, h1=7, a2=8, …, h8=63`), then ascending
   by the square index of `front_square`. This key is unique because each ray
   from a slider has at most one front piece. Color is **not** a sort key, and
   neither are string square names. For example, a skewer from `b2` (9) comes
   before one from `a7` (48), and for one queen a front on `f4` (29) comes
   before a front on `c7` (50).
4. **Skewerers:** bishop, rook or queen of either color. A bishop works only
   on diagonals, a rook only on ranks and files, and a queen on both. Kings,
   knights and pawns are never skewerers.
5. **What counts as a skewer.** For a skewerer S of color A, along one ray
   from S:
   - **front** F is the first occupied square on the ray, and F's piece is
     color not-A;
   - **rear** R is the first occupied square **beyond** F on the same ray, in
     the same direction away from S, and R's piece is also color not-A;
   - `VALUE[F] > VALUE[R]` (strictly), using the values in item 6.
   The ray is reported as a skewer iff all three hold. A piece further behind
   R is never considered.
6. **Values:** pawn 1, knight 3, bishop 3, rook 5, queen 9, king higher than
   all of them. In addition, **a pawn is never a rear piece** (Q2), and a king
   can never be a rear piece because nothing outranks it. Together these give
   front ∈ {rook, queen, king} and rear ∈ {knight, bishop, rook, queen}.
   - Equal values (rook–rook, bishop–knight, knight–bishop) are **not**
     skewers (Q1).
   - Front less valuable than rear is a (relative) pin, **not** a skewer.
   - A king in front is an absolute skewer and is reported.
7. **Purely geometric.** These do not affect the result:
   - **side to move.** Skewers are reported for both colors, and changing only
     the side-to-move field (while the position stays valid) does not change
     the result;
   - whether the skewerer is itself pinned;
   - whether the rear piece is defended;
   - whether the front piece can actually move off the line.
8. **Each ray is independent.** One slider can have several skewers on
   different rays, and each one is reported on its own. A piece can appear in
   several skewers. Nothing is de-duplicated.
9. **Purity:** no I/O, no engine, no LLM, no global mutable state. The board
   is local to the call. Module-level constants are immutable (tuples,
   frozensets, or a mapping that is not mutated, for example
   `types.MappingProxyType`).
10. **Logging:** define the module logger as shown above. Use no
    `logging.basicConfig`. The function creates, updates and deletes nothing,
    so no INFO log is required. One DEBUG line (canonical FEN and skewer
    count) is allowed. Do not use `print`.

String values: `skewerer_color` uses exactly the strings of
`chess.COLOR_NAMES[color]`. `skewerer_piece`, `front_piece` and `rear_piece`
use the strings of `chess.PIECE_NAMES[piece_type]`.

Implementation notes (not a test contract):
- Fronts: `board.attacks(slider) & board.occupied_co[not color]`. This
  already matches the line to the slider type and stops at the first piece.
- Rear: `attacks()` does not x-ray (storage lesson `7c1f4720-…`). For a
  front F, the rear is the nearest occupied square X on
  `chess.ray(S, F)` with `F in chess.between(S, X)` and
  `chess.between(F, X) & board.occupied` empty. An explicit step walk along
  the direction from S to F also works. Either way, the rear must be on the
  far side of F, never behind S.
- Do **not** import `tactics._parse_board`, `tactics._status_names` or any
  `forks._` name. Write local equivalents in `skewers.py`. Importing the
  public `TacticsError` is required.
- Do not modify `tactics.py`, `forks.py` or any other existing file.

## 4. Error behavior (exact)

- **Error class:** the existing `TacticsError(ValueError)` from
  `app.services.tactics`, imported and raised by `skewers.py`. No new class
  is defined (human goal: "reuse `TacticsError`"). No subclass is used either,
  so `type(exc) is TacticsError`.
- `find_skewers` raises `TacticsError` (never an HTTP error, never a bare
  `ValueError`) when:
  - (a) `chess.Board(fen)` raises `ValueError` (unparseable or empty FEN);
  - (b) the board parses but `board.is_valid()` is `False` (no kings, the
    side not to move in check, and so on).
- **Messages:** the same format as `tactics.py` and `forks.py`. There is no
  operation prefix (decision-004):
  - (a) `invalid FEN {fen!r} ({python-chess reason}); expected a valid FEN string`
  - (b) `invalid FEN {fen!r} (illegal position: {status flag names}); expected a reachable chess position`
- **Chaining:** (a) is raised `from exc`, so `__cause__` is the original
  python-chess `ValueError`. (b) is raised outside any `except` block, so
  `__cause__ is None`.
- Tests assert key phrases only: `"invalid FEN"`, `repr(fen)` and
  `"expected"`, plus the absence of a `"find skewers failed"` prefix.

## 5. Acceptance criteria (test names for `backend/tests/test_skewers.py`)

Imports in the test file:
`from app.services.skewers import Skewer, find_skewers` and
`from app.services.tactics import TacticsError`.

Expected values are written positionally in the order of section 3:
`Skewer(skewerer_square, skewerer_color, skewerer_piece, front_square, front_piece, rear_square, rear_piece)`.
Tests compare whole lists with `==`, so every field is asserted.

**FEN verification:** every FEN below was checked by hand. Both kings are
present, there are no pawns on ranks 1 or 8, castling and en passant are `-`,
the side not to move is not in check, and every ray of every slider of both
colors was traced to confirm that no other skewer exists. Before freezing the
tests, the tester must confirm each FEN with test-side python-chess in a
scratch check (not a frozen assertion): `chess.Board(fen).is_valid()` is
`True`, and the listed pieces are on the listed squares. If any FEN fails,
stop and report it to the orchestrator. Do not change the expected values.

### 5.1 Happy path: one skewer per slider type and front type (parametrized)

`test_skewer_is_reported_with_skewerer_front_and_rear`

| id | FEN | expected (whole list) |
|---|---|---|
| `rook-skewers-king-to-queen-on-file` | `4q3/8/8/4k3/8/8/8/K3R3 b - - 0 1` | `[Skewer("e1", "white", "rook", "e5", "king", "e8", "queen")]` |
| `bishop-skewers-king-to-rook` | `7k/1b6/8/3K4/8/5R2/8/8 w - - 0 1` | `[Skewer("b7", "black", "bishop", "d5", "king", "f3", "rook")]` |
| `rook-skewers-queen-to-rook-on-rank` | `7k/8/8/8/R2q2r1/8/8/7K w - - 0 1` | `[Skewer("a4", "white", "rook", "d4", "queen", "g4", "rook")]` |
| `queen-skewers-rook-to-knight-on-diagonal` | `8/7k/8/4n3/8/2r5/8/Q6K w - - 0 1` | `[Skewer("a1", "white", "queen", "c3", "rook", "e5", "knight")]` |
| `black-rook-skewers-queen-to-bishop` | `6k1/8/8/1B2Q2r/8/8/8/K7 w - - 0 1` | `[Skewer("h5", "black", "rook", "e5", "queen", "b5", "bishop")]` |

Hand-check notes:
- `rook-skewers-king-to-queen-on-file`: Black is to move because the e1 rook
  checks e5. The rook's rank-1 ray stops at its own king on a1. The e8
  queen's e-file ray stops at its own king, and its other rays are empty.
- `bishop-skewers-king-to-rook`: White is to move because b7 checks d5 along
  b7–c6–d5–e4–f3. The f3 rook's rank and file rays are empty.
- `rook-skewers-queen-to-rook-on-rank`: the d4 queen reaches a4 (front, with
  nothing behind it) and is blocked at g4 by its own rook. Its diagonal
  d4–e3–f2–g1 does not reach h1.
- `queen-skewers-rook-to-knight-on-diagonal`: the a1 queen's rank ray stops at
  its own king on h1, and its a-file is empty. The c3 rook's rays are empty.
- `black-rook-skewers-queen-to-bishop`: the rear is on the **left** of the
  front (direction h→a). The e5 queen's rank ray to h5 has nothing behind the
  rook, and its a1 diagonal ends at its own king. The g8 king is on no white
  line.

Coverage: skewerer types rook, bishop and queen. Skewerer colors white and
black. Front types king, queen and rook. Rear types queen, rook, knight and
bishop. Lines: file, rank, both diagonal directions, and rays running in both
directions.

### 5.2 Rear is the first piece behind the front

`test_rear_is_the_first_piece_behind_the_front`
FEN `7k/8/8/8/R1q1n1r1/8/8/7K w - - 0 1`.
Expected `[Skewer("a4", "white", "rook", "c4", "queen", "e4", "knight")]`.
An implementation that scans past the first piece behind the front, or picks
the most valuable one, would report `g4`/`"rook"` instead.

### 5.3 Ordering, both colors, side to move

- `test_skewers_of_one_slider_are_ordered_by_front_square_index_not_name`
  FEN `1n6/2r4k/8/4Q3/5r2/6n1/8/K7 w - - 0 1`.
  Expected:
  `[Skewer("e5", "white", "queen", "f4", "rook", "g3", "knight"), Skewer("e5", "white", "queen", "c7", "rook", "b8", "knight")]`.
  Same skewerer, so only the front key decides. f4 (29) < c7 (50) by index,
  while a name sort would put `c7` first. Check: the queen's a1 diagonal ends
  at its own king, and its h8 diagonal, rank and file are empty. The black
  rooks' rays are all empty.
- `test_skewers_are_ordered_by_skewerer_square_index_not_by_color_or_name`
  FEN `7k/R2q2n1/8/8/8/8/1r2Q1R1/7K w - - 0 1`.
  Expected:
  `[Skewer("b2", "black", "rook", "e2", "queen", "g2", "rook"), Skewer("a7", "white", "rook", "d7", "queen", "g7", "knight")]`.
  b2 (9) < a7 (48). A name sort (`a7` < `b2`) and a white-first color sort
  would both reverse the order. Check: the e2 queen's ray to b2 has nothing
  behind the rook on a2. The g2 rook's g-file reaches g7 with g8 empty behind
  it. The d7 queen's ray to a7 has nothing behind the rook.
- `test_result_does_not_depend_on_side_to_move`
  FEN `7k/R2q2n1/8/8/8/8/1r2Q1R1/7K b - - 0 1` gives the same expected list
  as the previous test.

### 5.4 Geometry note

There is no separate x-ray or pin test. 5.2 covers rear selection, and 5.5
covers front and rear color and the line type.

### 5.5 No qualifying skewer (parametrized, all expect `[]`)

`test_line_without_qualifying_skewer_returns_no_skewers`

| id | FEN | why no skewer |
|---|---|---|
| `front-less-valuable-is-a-pin` | `7k/8/8/8/R2n2q1/8/8/7K w - - 0 1` | knight (3) in front of queen (9): a pin, not a skewer |
| `equal-value-rooks` | `7k/8/8/8/R2r2r1/8/8/7K w - - 0 1` | rook in front of rook: equal value (Q1) |
| `equal-value-minor-pieces` | `7k/8/8/8/R2b2n1/8/8/7K w - - 0 1` | bishop in front of knight: equal value (Q1) |
| `rear-is-a-pawn` | `7k/8/8/8/R2q2p1/8/8/7K w - - 0 1` | rear pawns never count (Q2) |
| `front-is-own-piece` | `7k/8/8/8/R2Q2n1/8/8/7K b - - 0 1` | a4 rook's first piece is its own queen. Ignoring front color would report queen→knight. Black is to move because d4 checks h8 |
| `rear-is-own-piece` | `7k/8/8/8/R2q2N1/8/8/7K w - - 0 1` | piece behind the black queen is a white knight |
| `bishop-on-a-rank` | `7k/8/8/8/B2q2r1/8/8/7K w - - 0 1` | a bishop does not move along a rank |

Hand-check notes: in each case White's king is on h1 and Black's king is on h8.
Every black slider on rank 4 was traced. Its leftward ray ends at the a4
piece with nothing behind it, and its other rays are empty or end at its own
piece or king. In `front-is-own-piece`, the white queen's rays toward g4 and
h8 have nothing behind the knight and the king.

### 5.6 Positions with no skewers at all (parametrized)

`test_position_without_skewers_returns_empty_list`: assert
`isinstance(result, list)` and `result == []`.

| id | FEN |
|---|---|
| `start-position` | `rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1` |
| `bare-kings` | `4k3/8/8/8/8/8/8/4K3 w - - 0 1` |

### 5.7 Return shape and freshness

- `test_skewer_is_frozen_dataclass_with_documented_fields`: on FEN
  `7k/8/8/8/R2q2r1/8/8/7K w - - 0 1`:
  - `[f.name for f in dataclasses.fields(Skewer)] == ["skewerer_square", "skewerer_color", "skewerer_piece", "front_square", "front_piece", "rear_square", "rear_piece"]`;
  - `result[0].skewerer_square == "a4"`, `.skewerer_color == "white"`,
    `.skewerer_piece == "rook"`, `.front_square == "d4"`,
    `.front_piece == "queen"`, `.rear_square == "g4"`, `.rear_piece == "rook"`;
  - assigning to `result[0].front_square` raises
    `dataclasses.FrozenInstanceError`.
- `test_each_call_returns_a_new_list`: on the same FEN, `first = find_skewers(fen)`,
  then `first.clear()` and `second = find_skewers(fen)`. Assert
  `second is not first` and
  `second == [Skewer("a4", "white", "rook", "d4", "queen", "g4", "rook")]`.

### 5.8 Failure: invalid FEN (parametrized)

`test_invalid_fen_raises_tactics_error`, using
`pytest.raises(TacticsError) as exc_info`. For every case:
- `type(exc_info.value) is TacticsError` (the shared class, not a subclass);
- `str(exc_info.value)` contains `"invalid FEN"`, `repr(fen)` and
  `"expected"`;
- `not str(exc_info.value).startswith("find skewers failed")`.

| id | input | branch |
|---|---|---|
| `garbage` | `"not a fen"` | (a) parse failure |
| `empty` | `""` | (a) parse failure |
| `no-kings` | `"8/8/8/8/8/8/8/8 w - - 0 1"` | (b) `is_valid()` false |
| `opposite-side-in-check` | `"4k3/8/8/8/8/8/8/4R1K1 w - - 0 1"` | (b) Black (not to move) is in check |

### 5.9 Failure: exception chaining (parametrized)

- `test_unparseable_fen_error_chains_the_original_value_error`, cases
  `garbage` and `empty`:
  `isinstance(exc_info.value.__cause__, ValueError)` and
  `not isinstance(exc_info.value.__cause__, TacticsError)`.
- `test_illegal_position_error_has_no_chained_cause`, cases `no-kings` and
  `opposite-side-in-check`: `exc_info.value.__cause__ is None`.

### 5.10 Reviewer-only checks (not tests)

- `skewers.py` imports neither `fastapi` nor anything from `app.api`. From
  `app.services.tactics` it imports only `TacticsError`. It imports nothing
  from `app.services.forks`, and no `_`-prefixed name from any module.
- `skewers.py` defines no exception class.
- There are docstrings on the module, `Skewer`, `find_skewers` and every
  private helper. Every signature has type hints. Private names use `_`. The
  logger is `logging.getLogger(__name__)`. There is no `print` and no
  `basicConfig`.
- Module-level constants are immutable.
- No files other than the two in section 6 are created or changed (pipeline
  logs under `docs/orchestrator-runs/skewer-detection-2026-11-26/` excepted).
  Diff attribution is against the 45-entry baseline in `log.md`.

Test count: 5 + 1 + 3 + 7 + 2 + 2 + 4 + 2 + 2 = 28 test cases.

## 6. Files

Create:
- `backend/app/services/skewers.py`
- `backend/tests/test_skewers.py`

Do not touch:
- `backend/app/services/tactics.py`, `forks.py`, `coach.py`,
  `position_analysis.py`, `moves.py`, any other service, any router or
  schema, `backend/app/main.py`, `conftest.py`;
- `ai_chess_coach_project_plan.md`;
- `.memory/knowledge/`, `.memory/reference/`;
- any of the pre-existing modified or untracked files listed in `log.md`
  (`eval/`, `.eval-artifacts/` included).

No new dependencies (`python-chess` is already installed). No mocks: no
Stockfish (no `@pytest.mark.engine`), no LLM (no `@pytest.mark.llm`), no
network, no fixture files and no env vars.

## 7. Notes for the tester

- The red run will fail at collection with `ModuleNotFoundError` for
  `app.services.skewers`. Per `tdd-orchestration-pitfalls.md` #1, state in
  `red-proof.md` that this red run proves only that the module is missing,
  not each assertion. The tester role cannot add a stub.
- Per `tdd-orchestration-pitfalls.md` #2, record the sha256 of
  `backend/tests/test_skewers.py` in `red-proof.md`, and keep that file short
  (a failure summary, not the full traceback).
- Run the scratch FEN validity check described in section 5 before freezing.
- Use only the public interface (`find_skewers`, `Skewer`, `TacticsError`).

## 8. Out of scope

- Any API endpoint, router, schema, per-move payload, `main.py`, and any
  change to `coach.py` or `position_analysis.py`, including a `"skewer"`
  tactical alert (human-fixed; see Q5).
- Any edit to an existing file, including refactoring the shared FEN parsing
  in `tactics.py` and `forks.py` into a common helper.
- Pawn rears, equal-value skewers, and value or defense filters such as SEE
  (Q1, Q2).
- Move-based detection ("this move creates a skewer"). This slice analyses a
  static position only (Q4).
- X-ray attacks beyond the rear, discovered attacks, and relative pins
  (front less valuable than rear).
- Caching results, and lint or ruff (decision-009).
- Writing memory entries.

## 9. Open questions for the human (H1)

Each question has a default already applied in this spec, so the tests can be
written once the spec is approved. Changing an answer changes the sections
named.

- **Q1: equal values.** Default: strict `front > rear`, so rook in front of
  rook and bishop in front of knight are **not** skewers. Some sources call a
  rook–rook line a skewer when the rear is undefended. If equal values should
  count, the `equal-value-rooks` and `equal-value-minor-pieces` cases in 5.5
  become happy-path cases, and front types gain knight and bishop.
- **Q2: pawn rears.** Default: a pawn is never a rear piece, which matches
  the fork convention that pawns are never targets. If pawns should count,
  `rear-is-a-pawn` (5.5) becomes a happy-path case.
- **Q3: piece values.** Default: pawn 1, knight 3, bishop 3, rook 5, queen 9,
  king highest. Confirm, or name a different scale (for example bishop 3.25,
  which would make bishop-in-front-of-knight a skewer).
- **Q4: static position versus move.** This slice reports skewers that exist
  in a given FEN. A "move created a skewer" signal can be derived later by
  comparing positions before and after. Confirm this is acceptable.
- **Q5: wiring (not in this run).** Adding a skewer alert to `coach.py`
  needs edits to existing files and new alert names. The implementer can only
  create files (`tdd-orchestration-pitfalls.md` #0), so this needs a separate
  run with a human or coordinator step planned up front. Should one be
  scheduled?
- **Q6: plan alignment.** `ai_chess_coach_project_plan.md` does not list
  skewers (Phase 3 covers pins, forks and file control). Should the plan be
  updated by a human to record this feature? This run does not touch it.
