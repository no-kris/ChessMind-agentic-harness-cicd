# Implementer log: skewer-detection-2026-11-26

Stage 5 (implement), round 1 of 3. Role `implementer` (endpoint-builder). Date 2026-11-26.
Inputs: `spec.md` (revision 1, H1 approved), `red-proof.md` (G1 passed), `backend/tests/test_skewers.py`
(sha256 `36d5c66c8daeba946affded48a6775aea14e4baac6fe6b0d8c3d8addd518ad91` per red-proof; not modified).

## 1. Files created

- `backend/app/services/skewers.py` (new service module, the only production change)
- `docs/orchestrator-runs/skewer-detection-2026-11-26/implementer-log.md` (this file)

No existing file was modified. `tactics.py`, `forks.py`, `coach.py`, routers, schemas, `main.py`
and all tests are untouched. Nothing is wired into the API (spec section 8).

## 2. Regression status

**Pending.** The implementer has no test runner. No test result is claimed here; the tester's
Stage 6 green run is the check. The code paths below were traced by hand against each FEN.

## 3. Test-to-code map (`backend/app/services/skewers.py`)

| Test (red-proof section 7) | Code meant to make it pass |
|---|---|
| import `Skewer, find_skewers` (collection error) | `skewers.py:28` (`Skewer`), `skewers.py:113` (`find_skewers`) |
| `test_skewer_is_reported_with_skewerer_front_and_rear` (5 cases) | `skewers.py:89` fronts = `board.attacks(sq) & board.occupied_co[enemy]`; `skewers.py:90` rear via `_first_occupied_beyond` (`skewers.py:67-79`); color/type checks `skewers.py:95`; strict value check `skewers.py:97` |
| `test_rear_is_the_first_piece_behind_the_front` | `skewers.py:73-78` returns the first occupied square beyond the front (e4 knight), never a later one |
| `test_skewers_of_one_slider_are_ordered_by_front_square_index_not_name` | `skewers.py:89` iterates the attack `SquareSet` in ascending square index (f4=29 before c7=50) |
| `test_skewers_are_ordered_by_skewerer_square_index_not_by_color_or_name` | `skewers.py:117` scans `chess.SQUARES` ascending (b2=9 before a7=48); no color sort |
| `test_result_does_not_depend_on_side_to_move` | no use of `board.turn`, legal moves or pins anywhere; `attacks()` ignores side to move |
| `test_line_without_qualifying_skewer_returns_no_skewers` (7 cases) | pin / equal values: `skewers.py:97` (`<=` skips); rear pawn: `_REAR_TYPES` `skewers.py:24` checked at `:95`; front own piece: `occupied_co[enemy]` at `:89`; rear own piece: `rear_piece.color != enemy` at `:95`; bishop on rank: `attacks()` matches the line to the piece type |
| `test_position_without_skewers_returns_empty_list` (2 cases) | `skewers.py:116` starts a fresh `[]` returned unchanged when nothing qualifies |
| `test_skewer_is_frozen_dataclass_with_documented_fields` | `skewers.py:27-37` `@dataclass(frozen=True)` with fields in spec order |
| `test_each_call_returns_a_new_list` | `skewers.py:116` new list per call; no module cache |
| `test_invalid_fen_raises_tactics_error` (4 cases) | `skewers.py:46-59` `_parse_board`, local copy of the tactics/forks format, raises the imported `TacticsError` (`skewers.py:9`) with no operation prefix |
| `test_unparseable_fen_error_chains_the_original_value_error` (2) | `skewers.py:51-53` `raise ... from exc` |
| `test_illegal_position_error_has_no_chained_cause` (2) | `skewers.py:54-58` raised outside the `except` block |

## 4. Routes

None. This is a service module only (spec sections 1, 8). Public interface per spec section 3:
`Skewer` (frozen dataclass, 7 string fields) and `find_skewers(fen: str) -> list[Skewer]`.
Errors: `TacticsError` (spec section 4) with messages
`invalid FEN {fen!r} ({reason}); expected a valid FEN string` and
`invalid FEN {fen!r} (illegal position: {flags}); expected a reachable chess position`.
Plan line: none (spec "Source in the plan"; nearest is plan line 100).

## 5. Mocked components

None. The tests use no Stockfish, no LLM, no network. The module is pure: the board is local to
each call, constants are immutable (`frozenset`, `types.MappingProxyType`).

## 6. Spec conformance notes (section 5.10 reviewer checks)

- Imports: `logging`, `dataclasses.dataclass`, `types.MappingProxyType`, `chess`, and only
  `TacticsError` from `app.services.tactics`. No `fastapi`, no `app.api`, nothing from `forks`,
  no `_`-prefixed import. No exception class defined.
- `_status_names` and `_parse_board` are local copies (spec section 3 implementation notes).
- Docstrings on the module, `Skewer`, `find_skewers` and every helper; type hints on every
  signature; `logger = logging.getLogger(__name__)`; one DEBUG line; no `print`, no `basicConfig`.
- Values: pawn 1, knight 3, bishop 3, rook 5, queen 9, king 100 (Q3 default). Strict `front > rear`
  (Q1 default). Pawn never a rear (Q2 default).
- Rear lookup uses an explicit sign-step walk from the front away from the skewerer
  (spec section 3 implementation note, "explicit step walk ... also works").

## 7. Loop round findings

Round 1: no prior findings or failing output were given.

## 8. Lesson recorded

- Storage `proj-lessons`, entry_type `lesson`, classification `internal`, calling_role `implementer`
- entry_id: `c3dc9327-ab6d-4495-bb0e-1f282e3a6a9e`
- title: "Find the piece behind an attacked piece with a sign-step walk from the front square"
- Checked `list_entries` first: the only existing lesson (`7c1f4720-...`, attacks() and ascending
  SquareSet ordering) covers a different topic, so this is not a duplicate.

## 9. Deferred and follow-ups

- Wiring a skewer alert into `coach.py` / an endpoint: out of scope (spec Q5); needs a separate run
  with a human or coordinator step because it edits existing files.
- Shared FEN parsing (`_parse_board`, `_status_names`) is now duplicated in `tactics.py`,
  `forks.py` and `skewers.py`. Follow-up: a human-approved refactor into one shared helper
  (edits existing files, so not done here).
- FEN validity via python-chess was not machine-checked by the tester (red-proof section 4); the
  green run will confirm it indirectly.
