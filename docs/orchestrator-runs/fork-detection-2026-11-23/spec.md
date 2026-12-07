# Spec: multi-target fork detection service (Phase 3)

Run-id: `fork-detection-2026-11-23`
Author role: Planner
Status: awaiting H1 approval (revision 1)

## 1. Goal

Add a pure service module, `backend/app/services/forks.py`. It takes a FEN and
returns every **fork** for **both** sides. A fork is one pawn, knight, rook or
queen attacking two or more enemy non-pawn pieces at the same time. Each fork
reports the forking piece (square, color, type) and every target (squares and
types).

This is a service module only. There is no router, endpoint, schema,
`main.py` change, and no wiring into `coach.py` or `position_analysis.py`.

### Source in the plan

- `ai_chess_coach_project_plan.md` line 44 (Phase 3): "Build multi-target
  fork analysis for knight, pawn, and major piece threats in backend
  modules." This mandates:
  - the attacker set: knight, pawn and **major** pieces (section 2, item 5);
  - "multi-target": a fork has two or more targets, and all of them are
    reported, not only the first two (item 6; the three-target case in 5.1).
- Section 3 "Per-move path", the line "python-chess Tactics — detects pins,
  forks, file control". This module is the fork part. Wiring it into the
  per-move payload is Phase 4, and adding a `"fork"` tactical alert is Phase
  5. Both are out of scope (section 8).
- The plan checkbox on line 44 is **not** ticked by this run. Plan files are
  not modified.

### Standards and decisions applied

- `.memory/knowledge/coding-standards.md`: docstrings on the module, every
  class and every function (including private helpers). Type hints on every
  signature. `logger = logging.getLogger(__name__)` and no `print`. `_` prefix
  for private helpers, `UPPER_SNAKE_CASE` (`_UPPER_SNAKE_CASE` if private)
  constants. Error messages name the bad input and what was expected. The
  operation is named by a future router, not by the service (decision-004).
- `.memory/knowledge/testing-standards.md`: one test file per module,
  behavior-named tests, `@pytest.mark.parametrize` for repeated cases,
  explicit expected values that are not copied from the implementation, the
  public interface only, at least one happy-path and one failure test, and
  key-phrase assertions on error messages.
- decision-002: tests go in `backend/tests/`.
- decision-004: services never import FastAPI. They raise domain errors whose
  message has no operation prefix. A FEN that parses but fails
  `board.is_valid()` counts as an invalid FEN.
- decision-008: this slice is sized for one implement → review cycle.
- decision-009: lint is not a gate. pytest only.

## 2. Prior lessons consulted (mandatory section)

Retrieved **before** the approach was chosen. Every retrieval call used
`project_id: "proj-lessons"` and `classification_ceiling: "internal"`. All
hits came back with `retrieval_method: "keyword"` and `similarity_score: null`.

Queries used:

- R1: `fork detection tactics service module attackers targets` (top_k 5)
- R2: `domain error class invalid FEN message exception chaining service raises` (top_k 5)
- R3: `TDD orchestration pitfalls spec test gaps ordering` (top_k 5)
- R4: `red run import error assertions proven to fail stub how to apply` (top_k 5)
- R5: `implementer cannot edit existing files wiring` (top_k 5)

Storage: `mcp__storage__list_entries(project_id="proj-lessons")` returned
`[]`. There were no runtime lesson entries, so `read_entry` was not called.

| Source (`source_document` #`chunk_index`) | Class. | Found by | How it shaped this spec |
|---|---|---|---|
| `domain-errors-and-422-strings.md` #0 | internal | R2 | Confirms that services and routes must not both add prefixes. Section 4 keeps messages prefix-free, and 5.9 asserts that the message does not start with `"find forks failed"`. |
| `domain-errors-and-422-strings.md` #1 | internal | R1, R2, R3, R4 | "Have service modules raise plain domain errors … that only state what went wrong and what was expected. Let API routes … add the `"<operation> failed: "` prefix." This is applied directly: `forks.py` raises `TacticsError` (a `ValueError`, not a `KeyError`, so the `exc.args[0]` caveat does not apply) and never imports FastAPI. |
| `tdd-orchestration-pitfalls.md` #0 | internal | R1, R3, R4, R5 | This lesson describes three problems: a red run that stopped on a missing-module import, a 53 KB `red-proof.md`, and blocked wiring into `main.py`. Wiring is excluded from scope, and the possible future coach wiring is raised as Open Question Q5 for the human instead of being specified. |
| `tdd-orchestration-pitfalls.md` #1 | internal | R3, R4, R5 | "A red run that only fails to import code does not prove the test logic itself works." A brand-new module will fail its red run on `ModuleNotFoundError`, and the tester cannot write a stub. Section 7 therefore asks the tester to state this limitation in `red-proof.md`. The spec also requires several assertions that a plausible wrong implementation would fail (ordering by index not name, `__cause__`, fresh list, x-ray), so the green run checks real behavior. |
| `tdd-orchestration-pitfalls.md` #2 | internal | R4, R5 | "Store `sha256` file hashes in `red-proof.md` …" and "include a clear coordinator or human step in the plan up front" for wiring. Section 7 asks the tester to record a sha256 of `test_forks.py` rather than pasting large output. Wiring goes to Q5 as a human step. The "fail on real behavior" advice is about API tests and only partly applies here (see above). |
| `uvicorn-app-logger.md` #1 | internal | R2, R3, R4 | "In new backend files, just use `logging.getLogger(__name__)` and avoid `logging.basicConfig()`." Applied in section 3, item 10. |
| `windows-mounts-ruff-exe002.md` #0 | public | R2 | Not relevant. It is a ruff `EXE002` file-mode issue, and lint is not a gate (decision-009). It is noted only so the reviewer does not raise file-mode lint as a finding. |
| `mcp-per-role-isolation.md` #1 | internal | R2, R5 | Not relevant to the module contract. It concerns MCP role configuration. |
| `game-store-no-await.md` #0, #2 | internal | R4, R5 | Not relevant. The fork module has no store, no async code and no shared state. The only related point is the purity rule in section 3, item 9. |

The precedent `docs/orchestrator-runs/pin-detection-2026-11-17/review.md`
(not a lesson-store entry, but read as instructed) recorded four test gaps,
F1–F4. Each is closed by a named test in this spec:

| Pin review gap | Closed here by |
|---|---|
| F1: ordering tests passed under name or king-square sort | `test_forks_of_one_color_are_ordered_by_forker_square_index_not_name` (same color, index order ≠ name order ≠ first-target order) and `test_target_squares_are_ordered_by_square_index_not_by_name`. Several 5.1 cases also have index order ≠ name order. |
| F2: no `__cause__` check | `test_unparseable_fen_error_chains_the_original_value_error` and `test_illegal_position_error_has_no_chained_cause` |
| F3: no non-matching pieces behind or among targets | `test_slider_attacks_stop_at_the_first_piece_on_each_line` (enemy piece behind a target), plus the `bishop-is-not-a-forker`, `king-is-not-a-forker`, `pawns-are-not-targets`, `pawn-and-piece-is-one-target`, `own-pieces-are-not-targets` and `pawn-does-not-attack-backwards` cases |
| F4: fresh list per call not tested | `test_each_call_returns_a_new_list` |

## 3. Public interface (exact)

Module: `backend/app/services/forks.py`

```python
from app.services.tactics import TacticsError   # reused, see section 4 and Q1

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class Fork:
    """One fork: a single piece attacking two or more enemy non-pawn pieces at once."""
    forker_square: str               # e.g. "d5"
    forker_color: str                # "white" or "black"
    forker_piece: str                # "pawn", "knight", "rook" or "queen"
    target_squares: tuple[str, ...]  # >= 2 squares, ascending square index
    target_pieces: tuple[str, ...]   # same length/order as target_squares

def find_forks(fen: str) -> list[Fork]:
    """Return every fork for both colors in the position, ordered by forker square."""
```

The field order is exactly
`forker_square, forker_color, forker_piece, target_squares, target_pieces`.

Contract:

1. **Square format:** lowercase square names as produced by
   `chess.square_name` (`"a1"` to `"h8"`).
2. **Return type:** a new `list[Fork]` on every call. If there are no forks,
   the result is `[]` (not `None`). Mutating a returned list does not affect
   later calls.
3. **Ordering of forks (deterministic):** ascending by the python-chess square
   index of `forker_square` (`a1=0, b1=1, …, h1=7, a2=8, …, h8=63`). The key
   is unique because a square holds one piece. Color is **not** a sort key,
   and neither is the string square name or any target square. For example,
   a fork from `b1` (index 1) comes before a fork from `a2` (index 8).
4. **Ordering of targets:** `target_squares` is ascending by square index, not
   by name. For example, `f6` (45) comes before `c7` (50). `target_pieces[i]`
   is the type of the piece on `target_squares[i]`.
5. **Forkers (attackers).** A piece can be a forker if its type is **pawn,
   knight, rook or queen**. "Major piece" means rook or queen, the standard
   chess meaning, which the plan line uses alongside "knight, pawn". This
   gives:
   - **Bishops are not forkers** in this slice (they are minor pieces and the
     plan line does not list them). See Q2.
   - **Kings are not forkers.** See Q2.
6. **Targets.** A target of a forker F (color C) is a piece that meets all of
   these:
   - its color is not C;
   - its type is knight, bishop, rook, queen or **king** (pawns are never
     targets, see Q3);
   - it is on a square in `board.attacks(F's square)`.
   For pawns this means the two diagonal capture squares toward the enemy (a
   white pawn attacks up the board, a black pawn down). Pushes are not
   attacks. For rooks and queens, each line stops at the first occupied
   square, whatever its color. A piece behind it on the same line is **not**
   attacked (no x-ray). A knight's attacks are its eight jump squares.
   F is reported as a fork **iff it has two or more targets**. All of its
   targets are reported (multi-target), not just two.
7. **Purely geometric.** None of the following affects the result:
   - **side to move.** Forks are reported for both colors, and changing only
     the side-to-move field (while the position stays valid) does not change
     the result;
   - **pins on the forker.** A forker that is absolutely pinned to its own
     king is still reported;
   - **defended targets.** A target defended by its own side still counts;
   - **piece values.** A queen attacking two defended knights is still a
     fork.
   See Q3 for the value or defense filter that was not adopted.
8. **A piece may appear in more than one fork** (as a target of several
   forkers, or as a forker and as a target). Each fork is reported on its
   own. Nothing is de-duplicated across forks.
9. **Purity:** no I/O, no engine, no LLM, no global mutable state. The board
   is local to the call. Module-level constants must be immutable (tuples or
   frozensets).
10. **Logging:** define the module logger as shown above. Use no
   `logging.basicConfig`. The function creates, updates and deletes nothing,
   so no INFO log is required. One DEBUG line (canonical FEN and fork count)
   is allowed. Do not use `print`.

`forker_color` uses exactly the strings of `chess.COLOR_NAMES[color]`.
`forker_piece` and `target_pieces` entries use the strings of
`chess.PIECE_NAMES[piece_type]`. Value sets: `forker_piece` is one of
{`"pawn"`, `"knight"`, `"rook"`, `"queen"`}, and `target_pieces` entries are
from {`"knight"`, `"bishop"`, `"rook"`, `"queen"`, `"king"`}.

Implementation notes (not a test contract):
- `chess.Board.attacks(square)` already has the semantics of item 6: it
  ignores pins, stops sliders at the first piece, and gives pawn capture
  squares only. Intersect it with the enemy's non-pawn pieces.
- Do **not** import `tactics._parse_board` or `tactics._status_names`
  (private). Write local equivalents in `forks.py`. The precedent set the same
  rule for `moves.py`. Importing the **public** `TacticsError` is required.
- Do not modify `tactics.py` or any other existing file.

## 4. Error behavior (exact)

- **Error class:** the existing `TacticsError(ValueError)` from
  `app.services.tactics`, imported and raised by `forks.py`. No new class is
  defined. Its docstring ("Raised when a tactics query gets input it cannot
  analyse…") already covers fork queries, and using it gives a future router
  one tactics error to map. See Q1 for the alternatives.
- `find_forks` raises `TacticsError` (never an HTTP error, never a bare
  `ValueError`) when:
  - (a) `chess.Board(fen)` raises `ValueError` (unparseable or empty FEN);
  - (b) the board parses but `board.is_valid()` is `False` (no kings, the
    side not to move in check, and so on).
- **Messages:** identical in format to `tactics.py`. There is no operation
  prefix (decision-004):
  - (a) `invalid FEN {fen!r} ({python-chess reason}); expected a valid FEN string`
  - (b) `invalid FEN {fen!r} (illegal position: {status flag names}); expected a reachable chess position`
- **Chaining:**
  - (a) raise with `from exc`, so `__cause__` is the original python-chess
    `ValueError`, which is not itself a `TacticsError`;
  - (b) is not raised inside an `except` block, so `__cause__ is None`.
- Tests assert key phrases only: `"invalid FEN"`, `repr(fen)` and
  `"expected"`, plus the absence of a `"find forks failed"` prefix.

## 5. Acceptance criteria (test names for `backend/tests/test_forks.py`)

Imports in the test file:
`from app.services.forks import Fork, find_forks` and
`from app.services.tactics import TacticsError`.

Expected values are written positionally in the order of section 3:
`Fork(forker_square, forker_color, forker_piece, target_squares, target_pieces)`,
with tuples for the last two fields. Tests compare whole `Fork` values (or
whole lists) with `==`, so every field is asserted.

**FEN verification:** every FEN below was checked by hand. Both kings are
present, there are no pawns on ranks 1 or 8, castling and en passant are `-`,
the side not to move is not in check, and each listed attack was traced
square by square. Entries marked **[verify]** are the denser positions. The
tester must confirm each one before freezing the tests, with test-side
python-chess only:
`chess.Board(fen).is_valid()` is `True`, and the expected targets equal
`board.attacks(forker) & enemy non-pawns`. Do this in a scratch check, not as
a frozen assertion. If any FEN fails, stop and report it to the orchestrator.
Do not change the expected values.

### 5.1 Happy path: one fork per forker type (parametrized)

`test_fork_is_reported_with_forker_and_all_targets`

| id | FEN | expected (whole list) |
|---|---|---|
| `knight-forks-rook-and-queen` | `k7/2r5/5q2/3N4/8/8/8/7K w - - 0 1` | `[Fork("d5", "white", "knight", ("f6", "c7"), ("queen", "rook"))]` |
| `knight-royal-fork` | `r3k3/2N5/8/8/8/8/8/7K b - - 0 1` | `[Fork("c7", "white", "knight", ("a8", "e8"), ("rook", "king"))]` |
| `knight-three-targets` **[verify]** | `k7/2r1q3/5b2/3N4/8/8/8/7K w - - 0 1` | `[Fork("d5", "white", "knight", ("f6", "c7", "e7"), ("bishop", "rook", "queen"))]` |
| `white-pawn-fork` | `7k/8/8/3n1b2/4P3/8/8/K7 w - - 0 1` | `[Fork("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))]` |
| `black-pawn-fork` | `k7/8/8/3p4/2R1N3/8/8/7K w - - 0 1` | `[Fork("d5", "black", "pawn", ("c4", "e4"), ("rook", "knight"))]` |
| `rook-fork-file-and-rank` | `7k/3n4/8/8/3R2b1/8/8/K7 w - - 0 1` | `[Fork("d4", "white", "rook", ("g4", "d7"), ("bishop", "knight"))]` |
| `queen-fork-rank-and-diagonal` | `7k/8/8/R3q3/8/8/7K/8 w - - 0 1` | `[Fork("e5", "black", "queen", ("h2", "a5"), ("king", "rook"))]` |

Hand-check notes:
- `knight-royal-fork`: Black is to move because Black is in check. The black
  rook on a8 reaches c8 and e8 (its own king) but not c7. The white king on h1
  is not attacked.
- `knight-three-targets`: the knight on d5 attacks c7, e7 and f6 (and empty
  b4, b6, c3, e3, f4). The black queen on e7 attacks no white piece (the d5
  knight is not on any of its lines). The black rook on c7 is blocked by e7
  on rank 7 and attacks no white piece.
- `black-pawn-fork`: the black pawn on d5 attacks c4 and e4. The white rook
  on c4 and knight on e4 attack no black non-pawn piece.
- `queen-fork-rank-and-diagonal`: White is to move because the e5 queen
  checks h2 along e5–f4–g3–h2. The a5 rook's rank is blocked by the queen, so
  it has one target and no fork. Its a-file does not reach h8.

Coverage: forker types pawn (both colors), knight, rook and queen. Forker
color white and black. Target types knight, bishop, rook, queen and king.
Two-target and three-target forks. Name order differs from index order for
the targets in `knight-forks-rook-and-queen`, `knight-three-targets`,
`rook-fork-file-and-rank` and `queen-fork-rank-and-diagonal`.

### 5.2 Target ordering (dedicated)

`test_target_squares_are_ordered_by_square_index_not_by_name`: on FEN
`k7/2r1q3/5b2/3N4/8/8/8/7K w - - 0 1` assert
`result[0].target_squares == ("f6", "c7", "e7")` and
`result[0].target_pieces == ("bishop", "rook", "queen")`. A name sort would
give `("c7", "e7", "f6")`.

### 5.3 Fork ordering, both colors, side to move

- `test_forks_of_one_color_are_ordered_by_forker_square_index_not_name`
  **[verify]**
  FEN `7k/8/8/8/1b6/b7/N2n4/1Nn4K w - - 0 1`.
  Expected:
  `[Fork("b1", "white", "knight", ("d2", "a3"), ("knight", "bishop")), Fork("a2", "white", "knight", ("c1", "b4"), ("knight", "bishop"))]`.
  Both forks are white, so color cannot be the key. Sorting by name would put
  `a2` first. Sorting by first target index (`c1`=2 < `d2`=11) would also put
  `a2` first. Only forker index (b1=1 < a2=8) gives the expected order.
  Check: the black knight on d2 attacks only b1 among white pieces, and the
  black knight on c1 attacks only a2. Black bishops are not forkers. The white
  king on h1 and the black king on h8 are not attacked.
- `test_forks_for_both_sides_are_ordered_by_forker_square_not_by_color`
  **[verify]**
  FEN `7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 w - - 0 1`.
  Expected:
  `[Fork("d3", "black", "pawn", ("c2", "e2"), ("rook", "bishop")), Fork("e5", "white", "knight", ("g6", "d7"), ("bishop", "rook"))]`.
  The black fork comes first (d3=19 < e5=36). The e5 knight also attacks the
  d3 pawn, which is not a target.
- `test_result_does_not_depend_on_side_to_move`
  FEN `7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 b - - 0 1` gives the same expected list
  as the previous test.

### 5.4 Geometry rules

- `test_slider_attacks_stop_at_the_first_piece_on_each_line`
  FEN `7k/r7/8/8/R2n2b1/8/8/K7 w - - 0 1`.
  Expected `[Fork("a4", "white", "rook", ("d4", "a7"), ("knight", "rook"))]`.
  The black bishop on g4, behind the d4 knight on rank 4, is **not** a
  target. An x-ray implementation would add `"g4"`. The black rook on a7 has
  only one target (a4), so it is not a fork.
- `test_pinned_forker_is_still_reported`
  FEN `k3r3/8/3q4/6b1/4N3/8/8/4K3 w - - 0 1`.
  Arrange (test-side precondition):
  `chess.Board(fen).is_pinned(chess.WHITE, chess.E4)` is `True`.
  Expected `[Fork("e4", "white", "knight", ("g5", "d6"), ("bishop", "queen"))]`.
- `test_defended_targets_still_count`
  FEN `7k/8/4p3/3n1b2/4P3/8/8/K7 w - - 0 1`.
  Arrange (test-side precondition): `board.is_attacked_by(chess.BLACK, chess.D5)`
  and `board.is_attacked_by(chess.BLACK, chess.F5)` are both `True` (defended
  by the e6 pawn).
  Expected `[Fork("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))]`.

### 5.5 No qualifying fork (parametrized, all expect `[]`)

`test_position_without_qualifying_fork_returns_no_forks`

| id | FEN | why no fork |
|---|---|---|
| `bishop-is-not-a-forker` | `7k/r5n1/8/8/3B4/8/8/4K3 w - - 0 1` | the d4 bishop attacks a7 (rook) and g7 (knight), but bishops are not forkers |
| `king-is-not-a-forker` | `7k/8/8/3n1n2/4K3/8/8/8 w - - 0 1` | the e4 king attacks d5 and f5 knights, but kings are not forkers |
| `pawns-are-not-targets` | `7k/8/3p4/8/3R2p1/8/8/K7 w - - 0 1` | the d4 rook attacks only pawns (d6, g4) |
| `pawn-and-piece-is-one-target` | `7k/8/3p4/8/3R2b1/8/8/K7 w - - 0 1` | the d4 rook attacks pawn d6 and bishop g4, which is only one target |
| `own-pieces-are-not-targets` | `k7/2R5/5Q2/3N4/8/8/8/7K w - - 0 1` | the d5 knight attacks its own rook c7 and queen f6, and no white piece attacks two black non-pawns |
| `pawn-does-not-attack-backwards` | `7k/8/8/8/4P3/3n1b2/8/K7 w - - 0 1` | the black knight d3 and bishop f3 are behind the white e4 pawn |

### 5.6 Positions with no forks at all (parametrized)

`test_position_without_forks_returns_empty_list`: assert
`isinstance(result, list)` and `result == []`.

| id | FEN |
|---|---|
| `start-position` | `rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1` |
| `bare-kings` | `4k3/8/8/8/8/8/8/4K3 w - - 0 1` |

### 5.7 Return shape and freshness

- `test_fork_is_frozen_dataclass_with_documented_fields`: on FEN
  `k7/2r5/5q2/3N4/8/8/8/7K w - - 0 1`:
  - `[f.name for f in dataclasses.fields(Fork)] == ["forker_square", "forker_color", "forker_piece", "target_squares", "target_pieces"]`;
  - `result[0].forker_square == "d5"`, `.forker_color == "white"`,
    `.forker_piece == "knight"`, `.target_squares == ("f6", "c7")`,
    `.target_pieces == ("queen", "rook")`;
  - `isinstance(result[0].target_squares, tuple)` and
    `isinstance(result[0].target_pieces, tuple)`;
  - assigning to `result[0].forker_square` raises
    `dataclasses.FrozenInstanceError`.
- `test_each_call_returns_a_new_list`: on the same FEN, `first = find_forks(fen)`.
  Then `first.clear()` and `second = find_forks(fen)`. Assert
  `second is not first` and
  `second == [Fork("d5", "white", "knight", ("f6", "c7"), ("queen", "rook"))]`.

### 5.8 Failure: invalid FEN (parametrized)

`test_invalid_fen_raises_tactics_error`, with
`pytest.raises(TacticsError) as exc_info`. For every case, `str(exc_info.value)`
contains `"invalid FEN"`, `repr(fen)` and `"expected"`, and
`not str(exc_info.value).startswith("find forks failed")`.

| id | input | branch |
|---|---|---|
| `garbage` | `"not a fen"` | (a) parse failure |
| `empty` | `""` | (a) parse failure |
| `no-kings` | `"8/8/8/8/8/8/8/8 w - - 0 1"` | (b) `is_valid()` false |
| `opposite-side-in-check` | `"4k3/8/8/8/8/8/8/4R1K1 w - - 0 1"` | (b) Black (not to move) is in check |

### 5.9 Failure: exception chaining (parametrized)

- `test_unparseable_fen_error_chains_the_original_value_error`, cases
  `garbage` (`"not a fen"`) and `empty` (`""`):
  `isinstance(exc_info.value.__cause__, ValueError)` and
  `not isinstance(exc_info.value.__cause__, TacticsError)`.
- `test_illegal_position_error_has_no_chained_cause`, cases `no-kings` and
  `opposite-side-in-check` (same inputs as 5.8):
  `exc_info.value.__cause__ is None`.

### 5.10 Reviewer-only checks (not tests)

- `forks.py` imports neither `fastapi` nor anything from `app.api`. From
  `app.services.tactics` it imports only `TacticsError`, no `_`-prefixed name.
- There are docstrings on the module, `Fork`, `find_forks` and every private
  helper. Every signature has type hints. Private names use `_`. The logger
  is `logging.getLogger(__name__)`. There is no `print` and no `basicConfig`.
- Module-level constants are immutable.
- No files other than the two in section 6 are created or changed (pipeline
  logs under `docs/orchestrator-runs/fork-detection-2026-11-23/` excepted).
  Diff attribution is against the 39-file baseline in `log.md`.

Test count: 7 + 1 + 3 + 3 + 6 + 2 + 2 + 4 + 2 + 2 = 32 test cases.

## 6. Files

Create:
- `backend/app/services/forks.py`
- `backend/tests/test_forks.py`

Do not touch:
- `backend/app/services/tactics.py`, `coach.py`, `position_analysis.py`,
  `moves.py`, any other service, router or schema, `backend/app/main.py`,
  `conftest.py`;
- `ai_chess_coach_project_plan.md` (the checkbox stays unticked);
- `.memory/knowledge/`, `.memory/reference/`;
- any of the 39 pre-existing modified files listed in `log.md`.

No new dependencies. `python-chess` is already installed. There are no mocks:
no Stockfish (`@pytest.mark.engine` is not used), no LLM (`@pytest.mark.llm`
is not used), no network, no fixture files and no env vars.

## 7. Notes for the tester

- The red run will fail at collection with `ModuleNotFoundError` for
  `app.services.forks`. Per `tdd-orchestration-pitfalls.md` #1, state in
  `red-proof.md` that this red run proves only that the module is missing,
  not each assertion. The tester role cannot add a stub.
- Per `tdd-orchestration-pitfalls.md` #2, record the sha256 of
  `backend/tests/test_forks.py` in `red-proof.md`, and keep the file short (a
  summary of the failure, not the full traceback).
- Confirm every **[verify]** FEN (and preferably all FENs) with python-chess
  before freezing, as described in section 5.
- Use only the public interface (`find_forks`, `Fork`, `TacticsError`).

## 8. Out of scope

- Bishop and king forks (see Q2).
- Pawns as targets, and any value- or defense-based filtering ("real" versus
  "safe" forks, SEE). See Q3.
- Discovered attacks, x-ray attacks, en passant targets, threats created by a
  move (that is, "this move creates a fork"). This slice analyses a static
  position only. See Q4.
- Any API endpoint, router, schema or per-move payload (Phase 4). Adding a
  `"fork"` value to `tactical_alerts` or any change to `coach.py` or
  `position_analysis.py` (Q5).
- Refactoring shared FEN parsing between `tactics.py` and `forks.py`.
- Caching fork results.
- Lint and ruff (decision-009).
- Writing memory entries (the implementer's single lesson write is a separate
  run requirement in `log.md`).

## 9. Open questions for the human (H1)

Each question has a default already applied in this spec, so the tests can be
written once the spec is approved. Changing an answer changes the spec
sections named.

- **Q1: error class.** The default is to **reuse `TacticsError`** from
  `tactics.py` (section 4). Alternatives:
  - (B) a new `ForkError(TacticsError)` in `forks.py`, which is still caught
    by `except TacticsError`;
  - (C) a new independent `ForkError(ValueError)`, which mirrors how the pin
    run chose a new class over `MoveError`.
  The choice affects 5.8–5.9 imports only.
- **Q2: which pieces are forkers.** The default is pawn, knight, rook and
  queen. "Major" is read in its chess sense (rook and queen), so bishops and
  kings are excluded (section 3, item 5). Bishop forks are common in real
  games. Should they be included even though the plan line does not name
  them? And king forks? If yes, the cases `bishop-is-not-a-forker` and
  `king-is-not-a-forker` in 5.5 flip to happy-path cases.
- **Q3: which pieces are targets.** The default is enemy knight, bishop,
  rook, queen and king, with pawns excluded and no value or defense filter.
  For example, a queen attacking two defended knights counts. Alternatives:
  - include pawns;
  - require each target to be undefended or worth more than the forker.
  This changes 5.4 `test_defended_targets_still_count` and the
  `pawns-are-not-targets` and `pawn-and-piece-is-one-target` cases.
- **Q4: static position versus move.** This slice reports forks that exist in
  a given FEN. For coaching, the useful signal may be "the move just played
  created a fork". That is easy to derive later by comparing `find_forks` on
  `fen_before` and `fen_after`, but it is not in this slice. Confirm this is
  acceptable.
- **Q5: wiring (not in this spec).** Phase 5's context lists
  `"tactical_alerts": ["pin", "fork"]` and `coach.py` currently builds pin
  alerts only (`_pin_alerts`, `coach.py:105-127`). Fork alerts will need
  edits to the existing `backend/app/services/coach.py`, and maybe
  `position_analysis.py`, plus new alert names (decision-011 named
  `own_piece_pinned` and `opponent_piece_pinned`; the fork equivalents are
  undecided). The implementer can only create files
  (`tdd-orchestration-pitfalls.md` #0), so this needs a separate run with a
  human or coordinator step planned up front. Should a follow-up run be
  scheduled, and what alert names should it use?
