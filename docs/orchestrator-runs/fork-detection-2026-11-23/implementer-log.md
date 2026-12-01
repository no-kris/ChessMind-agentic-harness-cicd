# Implementer log: fork-detection-2026-11-23 (round 1 of 3)

Author role: implementer (endpoint-builder). Date: 2026-11-23.
Inputs: `spec.md` revision 1 (approved at H1, Q1-Q4 defaults, Q5 out of scope),
`red-proof.md` (frozen, G1 PASS), `backend/tests/test_forks.py`
(sha256 `6acead27...` per red-proof; not modified), style precedent
`backend/app/services/tactics.py`, `.memory/knowledge/coding-standards.md`.

Regression status: **pending**. The implementer cannot run tests. No test result
is claimed here; the tester's green run is the check (expected: 284 collected,
exit 0, per red-proof section 6).

## 1. Files created

- `backend/app/services/forks.py` (new, only production change)
- `docs/orchestrator-runs/fork-detection-2026-11-23/implementer-log.md` (this log)

No existing file was modified. No test file was created or modified.
`git status --short` before the build showed the 42-entry pre-existing state plus
the two new test files and the run directory; the only intended additions are the
two files above.

## 2. Approach

- `find_forks(fen)` parses with a local `_parse_board` (same messages and chaining
  as `tactics.py`), then scans `chess.SQUARES` in ascending index order.
- For each square, `_fork_from` keeps only pawn/knight/rook/queen
  (`_FORKER_TYPES`, a frozenset) and intersects `board.attacks(square)` with the
  enemy's knight/bishop/rook/queen/king squares (`_target_squares_of`). Two or
  more hits make a `Fork`; all hits are reported.
- `board.attacks` gives exactly the spec 3.6/3.7 semantics: no x-ray, pawn capture
  squares only (direction by color), pins and side to move ignored, no defender
  or value check.
- Ordering needs no explicit sort: `chess.SQUARES` and `SquareSet` iteration are
  both ascending square index, so forks are ordered by forker index and targets by
  target index (spec 3.3, 3.4).
- A new list is built on every call; no module-level mutable state.
- Reuses public `TacticsError` from `app.services.tactics` (Q1 default). Private
  helpers `_parse_board` / `_status_names` are re-implemented locally, not imported.
- No FastAPI, no `app.api` import, no I/O, no engine, no LLM. One DEBUG log line
  (fork count + canonical FEN); no `print`, no `basicConfig`.

## 3. Failing tests -> code meant to make them pass

All 32 cases were red only because `app.services.forks` did not exist
(`test_forks.py:6`). Line numbers refer to `backend/app/services/forks.py`.

| Test (spec item) | Code |
|---|---|
| import `Fork`, `find_forks` (all tests) | `forks.py:16-24` (`Fork`), `forks.py:74-83` (`find_forks`) |
| `test_fork_is_reported_with_forker_and_all_targets` x7 (5.1) | `forks.py:57-71` (`_fork_from`), `forks.py:49-54` (`_target_squares_of`), `forks.py:12-13` (forker/target type sets) |
| `test_target_squares_are_ordered_by_square_index_not_by_name` (5.2) | `forks.py:69-70` (tuples built by ascending `SquareSet` iteration) |
| `test_forks_of_one_color_are_ordered_by_forker_square_index_not_name` (5.3) | `forks.py:78` (scan of `chess.SQUARES` in index order) |
| `test_forks_for_both_sides_are_ordered_by_forker_square_not_by_color` (5.3) | `forks.py:62`, `forks.py:78` (both colors, one index-ordered scan) |
| `test_result_does_not_depend_on_side_to_move` (5.3) | `forks.py:62` (`board.attacks` ignores turn; no turn check anywhere) |
| `test_slider_attacks_stop_at_the_first_piece_on_each_line` (5.4) | `forks.py:62` (`board.attacks`, no x-ray) |
| `test_pinned_forker_is_still_reported` (5.4) | `forks.py:62` (`board.attacks` ignores pins; no `is_pinned` filter) |
| `test_defended_targets_still_count` (5.4) | `forks.py:62-64` (no defender / value filter) |
| `test_position_without_qualifying_fork_returns_no_forks` x6 (5.5) | `forks.py:12` (no bishop/king forkers), `forks.py:13` (no pawn targets), `forks.py:51-53` (enemy color only), `forks.py:63` (>= 2 targets) |
| `test_position_without_forks_returns_empty_list` x2 (5.6) | `forks.py:77`, `forks.py:83` (returns `[]`, never `None`) |
| `test_fork_is_frozen_dataclass_with_documented_fields` (5.7) | `forks.py:16-24` (`frozen=True`, field order), `forks.py:69-70` (tuples) |
| `test_each_call_returns_a_new_list` (5.7) | `forks.py:77` (fresh local list per call) |
| `test_invalid_fen_raises_tactics_error` x4 (5.8) | `forks.py:33-46` (`_parse_board`), `forks.py:27-30` (`_status_names`) |
| `test_unparseable_fen_error_chains_the_original_value_error` x2 (5.9) | `forks.py:37-40` (`raise ... from exc`) |
| `test_illegal_position_error_has_no_chained_cause` x2 (5.9) | `forks.py:41-45` (raised outside any `except`, `__cause__ is None`) |

`backend/tests/test_forks_spec_positions.py` does not import `forks.py` and is
unaffected.

## 4. Routes / contract

No route, method, request/response schema or status code: spec section 1 scopes
this to a pure service module (plan line 44, Phase 3). Contract implemented:
spec section 3 (interface, items 1-10) and section 4 (errors, messages, chaining).
Error messages have no operation prefix (decision-004); a future router adds it.

## 5. Mocked components

None. No Stockfish, no LLM, no network, no env vars (spec section 6). Nothing to
make replaceable.

## 6. Loop-round findings

Round 1: no prior findings or failing output to address.

## 7. Lesson recorded (mandatory human step)

- `mcp__storage__list_entries(project_id="proj-lessons", entry_type="lesson")`
  returned `[]`, so no existing lesson on this topic; one new lesson written.
- `entry_id`: `7c1f4720-6c71-4a8b-bb93-dfbe1b2b9478`
- `title`: "Use chess.Board.attacks and ascending SquareSet iteration for geometric
  tactics detectors"
- classification `internal`, project `proj-lessons`, `calling_role` `implementer`.
  No secrets, credentials, PII or confidential content.

## 8. Deferred / follow-ups (not done)

- Q5 wiring (fork alerts in `coach.py` / `position_analysis.py`, alert names)
  remains a separate run needing edits to existing files; not started.
- `_parse_board` / `_status_names` are now duplicated in `tactics.py` and
  `forks.py` (and the precedent noted the same for `moves.py`). A shared public
  FEN-parsing helper would need an edit to existing shared code; reported only
  (spec section 8 lists this refactor as out of scope).
- `.memory/knowledge/coding-standards.md` says error messages "name the
  operation"; decision-004 moves that to routers. Pre-existing tension, unchanged.

## 9. Refused tool calls

None.
