# Review: skewer-detection-2026-11-26 (Stage 8, round 1 of 3)

Role: reviewer. Date: 2026-11-26.
Inputs: `spec.md` (revision 1, H1 APPROVED; Q1–Q4 defaults accepted, Q5/Q6 out of scope),
`backend/tests/test_skewers.py` (sha256 `36d5c66c…ad91` per red-proof / green report),
`backend/app/services/skewers.py` (the only production file), `red-proof.md`,
`green-report-round-1.md`, `implementer-log.md`, `log.md`, and for conventions
`backend/app/services/forks.py` and `backend/app/services/tactics.py` (its `_parse_board` was located by search).

## Verdict: **pass**

No blocking findings. Non-blocking observations are listed at the end.

## Startup checks

- `.memory/SCOPE.md` names ChessMind, which matches this project.
- `.memory/project/MEMORY_INDEX.md` was read. No active entry is past its review date.

## Retrieved lessons (project `proj-lessons`, ceiling `internal`; all hits `retrieval_method: keyword`)

| Source | Chunk | Used for |
|---|---|---|
| `domain-errors-and-422-strings.md` | 0, 1 | Service raises a plain domain error with no operation prefix (check C8 below) |
| `uvicorn-app-logger.md` | 1 | New backend files use `logging.getLogger(__name__)` and no `basicConfig` (check R3) |
| `tdd-orchestration-pitfalls.md` | 0, 1 | The red run proved only that the module was missing, so I checked by hand that the assertions are non-vacuous and would fail against plausible wrong implementations (section "Tests vs. spec") |
| `tdd-orchestration-pitfalls.md` | 2 | The sha256 freeze holds: red-proof and green report record the same hash. The wiring that would need existing-file edits stays out of scope (check R5) |

## Code vs. spec (`backend/app/services/skewers.py`)

| # | Spec statement | Verified how |
|---|---|---|
| C1 | §3 `Skewer` is a frozen dataclass whose 7 fields come in the exact order given | `skewers.py:27-37` declares the fields in spec order, with `frozen=True` |
| C2 | §3 signature `find_skewers(fen: str) -> list[Skewer]`, with a new list on every call | `skewers.py:113-120`. There is a local `skewers: list[Skewer] = []` at :116 and no module cache |
| C3 | §3.3 ordering is by skewerer index, then front index, with no color or name sort | `skewers.py:117` iterates `chess.SQUARES` in ascending order. `skewers.py:89` iterates a `SquareSet`, which is ascending. There is no sort call and no color key |
| C4 | §3.4 skewerers are bishop, rook or queen, each on its own line type | `_SKEWERER_TYPES` at :13 is checked at :85. `board.attacks()` at :89 matches the line to the piece type |
| C5 | §3.5 front is the first occupied square and is an enemy; rear is the first occupied square beyond the front, in the same direction, and is an enemy; value is strictly greater | The front comes from `attacks() & occupied_co[enemy]` (:89), so it is the first blocker and an enemy. The rear comes from `_first_occupied_beyond` (:67-79), a sign-step walk from the front away from the skewerer that stops at the first occupied square. Because every front lies on a rank, file or diagonal from a slider, the sign step follows the true line. Rear color and type are checked at :95. The strict `>` holds because `<=` skips at :97. A piece further behind is never examined |
| C6 | §3.6 values P1/N3/B3/R5/Q9 with the king highest; pawn never rear; king never rear; equal values are not skewers | `_PIECE_VALUES` (:14-23, king = 100). `_REAR_TYPES` (:24) excludes pawn and king. Equal values are skipped by `<=` (:97). A pawn or knight front can never beat a rear of value 3 or more, so in practice the front set is {rook, queen, king}, as the spec states |
| C7 | §3.7 the result is purely geometric | The code never uses `board.turn`, legal moves, pins or defenders |
| C8 | §4 reuse `TacticsError` with the exact message formats (a)/(b), (a) raised `from exc`, (b) not chained, no operation prefix | `skewers.py:9` imports `TacticsError`. `_parse_board` (:46-59) matches the format in `forks.py:33-45` character for character. `from exc` is at :53, and the (b) raise at :55-58 is outside the `except` block. There is no `"find skewers failed"` prefix (lesson `domain-errors-and-422-strings.md` #1) |
| C9 | §3 string values come from `chess.COLOR_NAMES` and `chess.PIECE_NAMES`; squares come from `chess.square_name` | :101-107 |
| C10 | §8 out of scope: no router, endpoint, schema, `main.py`, `coach.py` or `position_analysis.py` wiring | The module defines no such thing. `git_status` shows the only new production entry is `?? backend/app/services/skewers.py` |

### §5.10 reviewer-only checks

| # | Check | Result |
|---|---|---|
| R1 | No `fastapi` or `app.api` import. Only `TacticsError` is imported from `tactics`. Nothing comes from `forks`, and no `_` name is imported | Pass. Imports at :3-9 are `logging`, `dataclass`, `MappingProxyType`, `chess` and `TacticsError` |
| R2 | No exception class is defined | Pass |
| R3 | Docstrings on the module, `Skewer`, `find_skewers` and every helper. Type hints everywhere. `_` prefix on private names. `getLogger(__name__)`. No `print` and no `basicConfig` | Pass. Module docstring at :1. Helpers `_status_names`, `_parse_board`, `_sign`, `_first_occupied_beyond` and `_skewers_from` all have docstrings and full type hints. Logger at :11. A single DEBUG line with the count and canonical FEN is at :119, which §3.10 allows (lesson `uvicorn-app-logger.md` #1) |
| R4 | Module constants are immutable | Pass. `frozenset` at :13 and :24, `MappingProxyType` at :14 |
| R5 | No files outside §6 were created or changed | Pass. Current `git_status` has 48 entries: the 45-entry baseline in `log.md`, plus `?? backend/tests/test_skewers.py`, `?? backend/app/services/skewers.py` and the run directory. Caveat: this role has no `git diff`, so further edits to files that were already ` M` (for example `tactics.py` and the four tracked test files) cannot be excluded by status alone. All 284 baseline tests still pass (green report) |

## Tests vs. spec (`backend/tests/test_skewers.py`)

Every acceptance criterion has a test with the spec's exact name, ids, FENs and expected values. Each one compares the whole list with `==`, so every field is asserted. The total is 28 cases, which matches §5.

| Spec | Test (approx. line) | Non-vacuous because |
|---|---|---|
| 5.1 (5 cases) | `test_skewer_is_reported_with_skewerer_front_and_rear` (:18-52) | Each case expects exactly one `Skewer`, so an implementation that returns `[]` fails. The cases cover all 3 skewerer types, both colors, king, queen and rook fronts, all four rear types, and rays in both directions |
| 5.2 | `test_rear_is_the_first_piece_behind_the_front` (:55-59) | An implementation that scans past the first rear, or picks by highest value, gets g4/rook and fails |
| 5.3 | `…front_square_index_not_name` (:62-69), `…skewerer_square_index_not_by_color_or_name` (:72-76), `test_result_does_not_depend_on_side_to_move` (:79-83) | A name sort, a white-first color sort, or a side-to-move filter each produce a different list and fail. I hand-traced both FENs: no other skewer exists, and the side not to move is not in check |
| 5.5 (7 cases) | `test_line_without_qualifying_skewer_returns_no_skewers` (:86-123) | Each case is a near-miss that a specific bug would turn into a false positive: no color check on front or rear, `>=` instead of `>`, a pawn allowed as rear, or a bishop on a rank. The positive tests in 5.1 rule out the trivial "always `[]`" pass |
| 5.6 | `test_position_without_skewers_returns_empty_list` (:126-144) | Asserts both `isinstance(list)` and `== []` (not `None`) |
| 5.7 | `test_skewer_is_frozen_dataclass_with_documented_fields` (:147-168), `test_each_call_returns_a_new_list` (:171-179) | Checks field order via `dataclasses.fields`, each attribute, `FrozenInstanceError`, `is not`, and the value after the first result is cleared |
| 5.8 (error path, 4 cases) | `test_invalid_fen_raises_tactics_error` (:182-201) | Checks `type(...) is TacticsError` (no subclass, no bare `ValueError`), the key phrases `"invalid FEN"`, `repr(fen)` and `"expected"`, and that the message does not start with `"find skewers failed"`. This matches the testing standard of asserting key phrases rather than whole strings |
| 5.9 (error path, 2 + 2 cases) | `test_unparseable_fen_error_chains_the_original_value_error` (:204-217), `test_illegal_position_error_has_no_chained_cause` (:220-232) | Checks the `__cause__` type on both branches |

Testing standards (`.memory/knowledge/testing-standards.md`): the tests use the public interface only, behavior-based names, `parametrize` for repeated cases, explicit expected values that do not echo the implementation, no mocks, network, engine or LLM, and include both happy-path and failure tests. All pass.

Test freeze: the sha256 in red-proof §3 equals the sha256 in green report §3 (`36d5c66c…ad91`). Green run: 312 passed, 28 of 28 in `test_skewers.py`.

## Non-blocking observations (no action required for this run)

- `backend/app/services/skewers.py:95`: the `rear_piece is None` check is dead code, because `_first_occupied_beyond` only returns occupied squares. This is harmless and does not violate the spec.
- `backend/app/services/skewers.py:67`: the signature line is long. Lint is not a gate (decision-009).
- The spec §5 scratch check of the FENs with python-chess was never run explicitly (red-proof §4). The green run confirms validity indirectly, and I hand-traced the FENs for 5.1 `black-rook-skewers-queen-to-bishop` and both 5.3 positions. The check is still formally unperformed.
- `log.md` Stage 5 records that the implementer's `list_entries` duplicate check (implementer-log §8) cannot be verified from the tool record. This is a process note, not a code defect.
- `_parse_board` and `_status_names` are now duplicated across `tactics.py`, `forks.py` and `skewers.py`. The spec requires this duplication. A shared helper is a candidate for a human-approved follow-up, as noted in implementer-log §9.
