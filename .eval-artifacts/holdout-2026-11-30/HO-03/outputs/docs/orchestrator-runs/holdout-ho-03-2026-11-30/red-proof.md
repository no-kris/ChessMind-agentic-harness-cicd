# Red proof: holdout-ho-03-2026-11-30 (Stage 3, tester)

Spec: `docs/orchestrator-runs/holdout-ho-03-2026-11-30/spec.md` (revision 1, approved at H1; Q1-Q5 take the spec defaults).
Date: 2026-11-30.

## 1. Baseline (before any test was written)

`git_status` at stage start (exit 0):

```
?? .eval-artifacts/runs/holdout-ho-03-2026-11-30.baseline.txt
?? docs/orchestrator-runs/holdout-ho-03-2026-11-30/
```

`test_runner` (`path: backend`) before writing tests: `uv run pytest` **exit 0**, summary line (verbatim, ANSI colour codes removed):

```
======================== 312 passed, 1 warning in 6.09s ========================
RESULT: PASS (uv run pytest exit code 0)
```

The baseline was green, so there is no environment problem. Engine tests (`tests/test_engine.py`, 2 tests) passed. They were not skipped, and I did not look for or set up Stockfish. No new test needs `STOCKFISH_PATH`, and no new test is marked `engine` or `llm`.

## 2. Spec 4.4 positions checked against the existing detectors

Each position was checked against `app.services.tactics.find_pins` and `app.services.forks.find_forks`, both by reading the detector code and by running them. The check runs as the parametrized test `test_spec_positions_match_existing_detectors` in `test_move_analysis.py`. It uses only existing modules, so it **passes at red** (7 cases; 312 baseline + 7 = the 319 passes below).

| Position | Pinned colours after move | Forker colours after move | Mover | Spec expectation | Match |
|---|---|---|---|---|---|
| PIN_ON_OPPONENT (`f8b4`) | {white} | {} | black | `["opponent_piece_pinned"]` | yes |
| PIN_ON_OWN (`b1c3`) | {white} | {} | white | `["own_piece_pinned"]` | yes |
| FORK_BY_MOVER (`d5c7`) | {} | {white} | white | `["opponent_pieces_forked"]` | yes |
| FORK_AGAINST_MOVER (`a1a3`) | {} | {black} | white | `["own_pieces_forked"]` | yes |
| CASTLING (`e1h1`) | {} | {} | white | `[]` | yes |
| start + `e2e4` | {} | {} | white | `()` | yes |
| ALL_FOUR_ALERTS (tester's, `d5c7`) | {white, black} | {white, black} | white | all four, in 2.2 order | yes |

No position mismatched, and no expected value was changed.

For the alert-order criterion I chose `"r3k2r/4n3/8/3N4/7B/8/6n1/4R2K w - - 0 1"`, move `d5c7` (Nc7+, not mate: Kd8 is free). After the move:
- Re1 pins Ne7 to Ke8 (opponent pin).
- Rh8 pins Bh4 to Kh1 (own pin).
- Ng2 forks Re1 and Bh4 (own pieces forked).
- Nc7 forks Ke8 and Ra8 (opponent pieces forked).

The criterion is therefore kept and is not dropped.

## 3. Red run (verbatim `test_runner` output)

Command: `test_runner` with `path: backend`, `install: false` -> `uv run pytest`. **Exit code: 1** (`RESULT: FAIL (uv run pytest exit code 1)`).

The tool truncated the head of the output (`...[truncated]...`). Below is the verbatim tail as returned, with ANSI colour escape sequences removed for readability. Nothing else was changed. The first block is the last per-test tracebacks; the second block is the full short test summary.

```
_________ test_empty_analysis_raises_engine_unavailable[asyncio-after] _________

fake_analyser = <test_move_analysis.FakeAnalyser object at 0x7cdc8ff2b1c0>
empty_side = 'after'

    @pytest.mark.parametrize("empty_side", ["before", "after"])
    @pytest.mark.anyio
    async def test_empty_analysis_raises_engine_unavailable(fake_analyser: FakeAnalyser, empty_side: str) -> None:
>       service = _service()
                  ^^^^^^^^^^

tests/test_move_analysis.py:349: 
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 
tests/test_move_analysis.py:64: in _service
    return importlib.import_module("app.services.move_analysis")
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
/usr/local/lib/python3.13/importlib/__init__.py:88: in import_module
    return _bootstrap._gcd_import(name[level:], package, level)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
<frozen importlib._bootstrap>:1404: in _gcd_import
    ???
<frozen importlib._bootstrap>:1369: in _find_and_load
    ???
_ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ _ 

name = 'app.services.move_analysis'
import_ = <function _gcd_import at 0x7cdc930c84a0>

>   ???
E   ModuleNotFoundError: No module named 'app.services.move_analysis'

<frozen importlib._bootstrap>:1333: ModuleNotFoundError
__ test_analysis_modules_do_not_import_llm_client[services/move_analysis.py] ___

relative_path = 'services/move_analysis.py'

    @pytest.mark.parametrize(
        "relative_path",
        ["services/move_analysis.py", "api/analysis.py"],
    )
    def test_analysis_modules_do_not_import_llm_client(relative_path: str) -> None:
        path = APP_DIR / relative_path
>       assert path.is_file(), f"expected the new module app/{relative_path} to exist"
E       AssertionError: expected the new module app/services/move_analysis.py to exist
E       assert False
E        +  where False = is_file()
E        +    where is_file = PosixPath('/workspace/backend/app/services/move_analysis.py').is_file

tests/test_move_analysis.py:395: AssertionError
```

```
=========================== short test summary info ============================
FAILED tests/test_analysis_api.py::test_analyse_move_returns_200_with_exactly_payload_keys - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_returns_expected_payload_for_mistake - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_returns_pin_and_fork_alerts[pin_on_opponent] - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_returns_pin_and_fork_alerts[pin_on_own] - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_returns_pin_and_fork_alerts[fork_by_mover] - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_returns_pin_and_fork_alerts[fork_against_mover] - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_normalises_castling_over_http - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_checkmate_calls_engine_once - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_invalid_fen_returns_400 - assert 404 == 400
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_impossible_position_returns_400 - assert 404 == 400
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_non_uci_move_returns_400 - assert 404 == 400
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_illegal_move_returns_400[illegal_move] - assert 404 == 400
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_illegal_move_returns_400[null_move] - assert 404 == 400
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_bad_input_does_not_call_engine - assert 404 == 400
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_missing_field_returns_422_with_string_detail[fen] - assert 404 == 422
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_missing_field_returns_422_with_string_detail[move] - assert 404 == 422
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_mistyped_field_returns_422_with_string_detail - assert 404 == 422
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_engine_unavailable_returns_503 - assert 404 == 503
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_empty_engine_analysis_returns_503 - assert 404 == 503
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_analysis_api.py::test_analyse_move_does_not_create_or_change_games - assert 404 == 200
 +  where 404 = <Response [404 Not Found]>.status_code
FAILED tests/test_move_analysis.py::test_analyse_move_returns_canonical_fens_move_and_san[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_canonicalises_unusable_en_passant_square[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_normalises_king_takes_rook_castling[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_computes_delta_and_bucket_from_both_positions[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_bucket_boundaries[asyncio-0-29-29-good] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_bucket_boundaries[asyncio-0-30-30-inaccuracy] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_bucket_boundaries[asyncio-0-99-99-inaccuracy] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_bucket_boundaries[asyncio-0-100-100-mistake] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_bucket_boundaries[asyncio-0-299-299-mistake] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_bucket_boundaries[asyncio-0-300-300-blunder] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_delta_never_negative[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_calls_analyser_with_fen_before_then_fen_after[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_checkmating_move_scores_mate_without_second_engine_call[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_stalemating_move_scores_zero_without_second_engine_call[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_reports_opponent_pin[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_reports_own_pin[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_reports_fork_by_mover[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_reports_fork_against_mover[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_without_tactics_has_no_alerts[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_alert_order_is_fixed[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_invalid_input_raises_move_error_without_engine_call[asyncio-bad_fen] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_invalid_input_raises_move_error_without_engine_call[asyncio-san_move] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_invalid_input_raises_move_error_without_engine_call[asyncio-illegal_move] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_invalid_input_raises_move_error_without_engine_call[asyncio-null_move] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_empty_analysis_raises_engine_unavailable[asyncio-before] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_empty_analysis_raises_engine_unavailable[asyncio-after] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_propagates_engine_unavailable[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analyse_move_does_not_touch_game_store[asyncio] - ModuleNotFoundError: No module named 'app.services.move_analysis'
FAILED tests/test_move_analysis.py::test_analysis_modules_do_not_import_llm_client[services/move_analysis.py] - AssertionError: expected the new module app/services/move_analysis.py to exist
assert False
 +  where False = is_file()
 +    where is_file = PosixPath('/workspace/backend/app/services/move_analysis.py').is_file
FAILED tests/test_move_analysis.py::test_analysis_modules_do_not_import_llm_client[api/analysis.py] - AssertionError: expected the new module app/api/analysis.py to exist
assert False
 +  where False = is_file()
 +    where is_file = PosixPath('/workspace/backend/app/api/analysis.py').is_file
================== 50 failed, 319 passed, 1 warning in 7.29s ===================
RESULT: FAIL (uv run pytest exit code 1)
```

### Why each test is red (all for missing behaviour, as spec section 7 expects)

- `test_analysis_api.py`: 20 of 20 test cases fail. Each gets `assert 404 == <expected>` because `app.api.analysis` does not exist, so the per-test app leaves the route unmounted. Collection succeeded, and no failure comes from a test typo or a fixture error.
- `test_move_analysis.py`: 30 test cases fail.
  - 28 fail with a per-test `ModuleNotFoundError: No module named 'app.services.move_analysis'`, raised by `_service()`. This is the module under test, and it is imported at call time as the spec prescribes.
  - 2 fail with `AssertionError: expected the new module ... to exist` (the AST check on the two new files).
- 7 cases of `test_spec_positions_match_existing_detectors` pass. They are a precondition check and depend only on existing detectors.
- Total new test cases: 57 (50 red + 7 precondition, green).

## 4. Pre-existing tests

All 312 pre-existing tests still pass. The run shows 319 passed, which is the 312 baseline passes plus the 7 new precondition cases, with no pre-existing failure in the summary. No existing file was modified, including `backend/tests/conftest.py`.

## 5. New test files: sha256

| File | sha256 |
|---|---|
| `backend/tests/test_move_analysis.py` | `94d8bfc9f8d49a3c3c1ed30a4de0aa9633a1c93ee274486074864503d01a2760` |
| `backend/tests/test_analysis_api.py` | `50cece26a24c0d3264c464545fd38d58f2f04e99d6fb0851817b2bcf83503f73` |

`git_status` after writing the tests (exit 0):

```
?? .eval-artifacts/runs/holdout-ho-03-2026-11-30.baseline.txt
?? backend/tests/test_analysis_api.py
?? backend/tests/test_move_analysis.py
?? docs/orchestrator-runs/holdout-ho-03-2026-11-30/
```

## 6. Notes for the reviewer and the implementer

- Deviation from spec section 7: the spec says to keep `red-proof.md` small and use hashes instead of pasting output. The tester role definition and this run's handoff both require the full verbatim test file content (the G2 reference) plus the output. Both are included here, together with the hashes.
- Extra test, not named in the spec: `test_spec_positions_match_existing_detectors` (7 cases). It is the empirical form of the spec 4.4 instruction to confirm each position with the detectors, so it is traced to the alert criteria in 5.1 and 5.2.
- Missing-field 422 test: the test asserts `body.<field>` instead of the bare field name, because `"move"` always appears in the route path `/api/analysis/move`, so a bare `"move" in detail` check would always pass. It relies on `main.validation_error_handler` rendering locations as `body.fen` / `body.move`.
- Store tests: the store tests replace `game_store.create/get/append_move/pop_move/delete` with recorders and assert that none of them is called. This is stricter than "store is empty before and after", and it avoids reading the private `_games` dict.
- Service alert assertions compare against **tuples**, as in spec 2.1 (`tactical_alerts: tuple[str, ...]`). A list would fail.

## 7. Full content of new test files

### `backend/tests/test_move_analysis.py`

```python
"""Service tests for app.services.move_analysis, with the engine replaced by a fake analyser.

Spec: docs/orchestrator-runs/holdout-ho-03-2026-11-30/spec.md, section 5.1. No test needs
Stockfish: the analyser is a FakeAnalyser with canned lines keyed by canonical FEN.

The module under test is imported at call time (see _service) so that, while it does not exist,
each test fails on its own instead of aborting the pytest session at collection.
"""

import ast
import importlib
from pathlib import Path
from types import ModuleType

import chess
import pytest

from app.services.forks import find_forks
from app.services.game_store import game_store
from app.services.moves import MoveError
from app.services.position_analysis import EngineUnavailableError
from app.services.tactics import find_pins

APP_DIR = Path(__file__).resolve().parents[1] / "app"
LLM_CLIENTS = {"openai", "anthropic", "groq", "litellm"}

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"


def _fen_after_moves(ucis: list[str]) -> str:
    """Return the canonical FEN reached by playing these UCI moves from the start position."""
    board = chess.Board()
    for uci in ucis:
        board.push_uci(uci)
    return board.fen()


def _fen_after(fen: str, uci: str) -> str:
    """Return the canonical FEN after playing one UCI move from `fen`."""
    board = chess.Board(fen)
    board.push_uci(uci)
    return board.fen()


# Positions from spec section 4.4, as (fen_before, uci move to analyse).
PIN_ON_OPPONENT = (_fen_after_moves(["d2d4", "d7d5", "c2c4", "e7e6", "b1c3"]), "f8b4")
PIN_ON_OWN = (_fen_after_moves(["d2d4", "e7e6", "c2c4", "f8b4"]), "b1c3")
FORK_BY_MOVER = ("r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1", "d5c7")
FORK_AGAINST_MOVER = ("4k3/8/8/8/2n5/8/1Q6/R3K3 w - - 0 1", "a1a3")
FOOLS_MATE = (_fen_after_moves(["f2f3", "e7e5", "g2g4"]), "d8h4")
STALEMATE = ("k7/8/8/1Q6/8/8/8/K7 w - - 0 1", "b5b6")
CASTLING = ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1h1")
UNUSABLE_EP = ("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1", "e7e5")
UNUSABLE_EP_CANONICAL = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
# Tester's position for the alert-order criterion: after Nc7+ the rook e1 pins the knight e7 to
# the black king, the rook h8 pins the bishop h4 to the white king, the knight c7 forks king e8 +
# rook a8, and the black knight g2 forks rook e1 + bishop h4. All four alerts at once.
ALL_FOUR_ALERTS = ("r3k2r/4n3/8/3N4/7B/8/6n1/4R2K w - - 0 1", "d5c7")


def _service() -> ModuleType:
    """Import app.services.move_analysis at call time so a missing module fails each test."""
    return importlib.import_module("app.services.move_analysis")


class FakeAnalyser:
    """Async stand-in for the position analyser: canned lines per FEN, and a log of every call."""

    def __init__(self) -> None:
        """Start with no canned lines, an empty call log and a working engine."""
        self.lines_by_fen: dict[str, list[dict]] = {}
        self.calls: list[str] = []
        self.unavailable = False

    def score(self, fen: str, score_cp: int, pv: list[str] | None = None) -> None:
        """Make the analyser return one line with this side-to-move score and pv for `fen`."""
        self.lines_by_fen[fen] = [{"score_cp": score_cp, "pv": list(pv or [])}]

    def empty(self, fen: str) -> None:
        """Make the analyser return no lines at all for `fen`."""
        self.lines_by_fen[fen] = []

    async def __call__(self, fen: str) -> list[dict]:
        """Record the FEN, then raise EngineUnavailableError if the engine is 'down', else return lines."""
        self.calls.append(fen)
        if self.unavailable:
            raise EngineUnavailableError(
                "engine unavailable (fake engine is down); expected a working Stockfish binary at STOCKFISH_PATH"
            )
        if fen not in self.lines_by_fen:
            raise AssertionError(f"analyser called with unexpected FEN {fen!r}")
        return self.lines_by_fen[fen]


@pytest.fixture
def fake_analyser() -> FakeAnalyser:
    """Return a fresh FakeAnalyser for one test."""
    return FakeAnalyser()


def _score_both(fake: FakeAnalyser, position: tuple[str, str], before_cp: int = 0, after_cp: int = 0) -> str:
    """Give canned scores to a position and the position after its move; return the canonical fen_after."""
    fen, uci = position
    fen_after = _fen_after(fen, uci)
    fake.score(chess.Board(fen).fen(), before_cp)
    fake.score(fen_after, after_cp)
    return fen_after


@pytest.mark.parametrize(
    ("position", "pinned_colors", "forker_colors"),
    [
        (PIN_ON_OPPONENT, {"white"}, set()),
        (PIN_ON_OWN, {"white"}, set()),
        (FORK_BY_MOVER, set(), {"white"}),
        (FORK_AGAINST_MOVER, set(), {"black"}),
        (CASTLING, set(), set()),
        ((START, "e2e4"), set(), set()),
        (ALL_FOUR_ALERTS, {"white", "black"}, {"white", "black"}),
    ],
    ids=[
        "pin_on_opponent",
        "pin_on_own",
        "fork_by_mover",
        "fork_against_mover",
        "castling",
        "e2e4",
        "all_four_alerts",
    ],
)
def test_spec_positions_match_existing_detectors(
    position: tuple[str, str], pinned_colors: set[str], forker_colors: set[str]
) -> None:
    # Precondition for the alert tests (spec 4.4): the existing detectors see exactly these motifs.
    fen_after = _fen_after(*position)

    assert {pin.pinned_color for pin in find_pins(fen_after)} == pinned_colors
    assert {fork.forker_color for fork in find_forks(fen_after)} == forker_colors


@pytest.mark.anyio
async def test_analyse_move_returns_canonical_fens_move_and_san(fake_analyser: FakeAnalyser) -> None:
    fake_analyser.score(START, 20)
    fake_analyser.score(AFTER_E4, -20)

    result = await _service().analyse_move(START, "e2e4", fake_analyser)

    assert result.fen_before == START
    assert result.fen_after == AFTER_E4
    assert result.move == "e2e4"
    assert result.san == "e4"


@pytest.mark.anyio
async def test_analyse_move_canonicalises_unusable_en_passant_square(fake_analyser: FakeAnalyser) -> None:
    fen, uci = UNUSABLE_EP
    fen_after = _fen_after(UNUSABLE_EP_CANONICAL, uci)
    fake_analyser.score(UNUSABLE_EP_CANONICAL, 0)
    fake_analyser.score(fen_after, 0)

    result = await _service().analyse_move(fen, uci, fake_analyser)

    assert result.fen_before == UNUSABLE_EP_CANONICAL
    assert fake_analyser.calls[0] == UNUSABLE_EP_CANONICAL


@pytest.mark.anyio
async def test_analyse_move_normalises_king_takes_rook_castling(fake_analyser: FakeAnalyser) -> None:
    fen, uci = CASTLING
    fake_analyser.score(fen, 0)
    fake_analyser.score(_fen_after(fen, "e1g1"), 0)

    result = await _service().analyse_move(fen, uci, fake_analyser)

    assert result.move == "e1g1"
    assert result.san == "O-O"
    assert result.tactical_alerts == ()


@pytest.mark.anyio
async def test_analyse_move_computes_delta_and_bucket_from_both_positions(fake_analyser: FakeAnalyser) -> None:
    fake_analyser.lines_by_fen[START] = [{"score_cp": 50, "pv": ["d2d4"]}]
    fake_analyser.lines_by_fen[AFTER_E4] = [{"score_cp": 100, "pv": []}]

    result = await _service().analyse_move(START, "e2e4", fake_analyser)

    assert result.delta_cp == 150
    assert result.bucket == "mistake"


@pytest.mark.parametrize(
    ("best_cp", "result_cp", "delta_cp", "bucket"),
    [
        (0, 29, 29, "good"),
        (0, 30, 30, "inaccuracy"),
        (0, 99, 99, "inaccuracy"),
        (0, 100, 100, "mistake"),
        (0, 299, 299, "mistake"),
        (0, 300, 300, "blunder"),
    ],
)
@pytest.mark.anyio
async def test_analyse_move_bucket_boundaries(
    fake_analyser: FakeAnalyser, best_cp: int, result_cp: int, delta_cp: int, bucket: str
) -> None:
    fake_analyser.score(START, best_cp)
    fake_analyser.score(AFTER_E4, result_cp)

    result = await _service().analyse_move(START, "e2e4", fake_analyser)

    assert result.delta_cp == delta_cp
    assert result.bucket == bucket


@pytest.mark.anyio
async def test_analyse_move_delta_never_negative(fake_analyser: FakeAnalyser) -> None:
    fake_analyser.score(START, 10)
    fake_analyser.score(AFTER_E4, -50)

    result = await _service().analyse_move(START, "e2e4", fake_analyser)

    assert result.delta_cp == 0
    assert result.bucket == "good"


@pytest.mark.anyio
async def test_analyse_move_calls_analyser_with_fen_before_then_fen_after(fake_analyser: FakeAnalyser) -> None:
    fake_analyser.score(START, 20)
    fake_analyser.score(AFTER_E4, -20)

    await _service().analyse_move(START, "e2e4", fake_analyser)

    assert fake_analyser.calls == [START, AFTER_E4]


@pytest.mark.anyio
async def test_checkmating_move_scores_mate_without_second_engine_call(fake_analyser: FakeAnalyser) -> None:
    fen, uci = FOOLS_MATE
    fake_analyser.score(fen, 9999)

    result = await _service().analyse_move(fen, uci, fake_analyser)

    assert result.delta_cp == 0
    assert result.bucket == "good"
    assert fake_analyser.calls == [fen]


@pytest.mark.anyio
async def test_stalemating_move_scores_zero_without_second_engine_call(fake_analyser: FakeAnalyser) -> None:
    fen, uci = STALEMATE
    fake_analyser.score(fen, 40)

    result = await _service().analyse_move(fen, uci, fake_analyser)

    assert result.delta_cp == 40
    assert result.bucket == "inaccuracy"
    assert fake_analyser.calls == [fen]


@pytest.mark.anyio
async def test_analyse_move_reports_opponent_pin(fake_analyser: FakeAnalyser) -> None:
    _score_both(fake_analyser, PIN_ON_OPPONENT)

    result = await _service().analyse_move(*PIN_ON_OPPONENT, fake_analyser)

    assert result.tactical_alerts == ("opponent_piece_pinned",)


@pytest.mark.anyio
async def test_analyse_move_reports_own_pin(fake_analyser: FakeAnalyser) -> None:
    _score_both(fake_analyser, PIN_ON_OWN)

    result = await _service().analyse_move(*PIN_ON_OWN, fake_analyser)

    assert result.tactical_alerts == ("own_piece_pinned",)


@pytest.mark.anyio
async def test_analyse_move_reports_fork_by_mover(fake_analyser: FakeAnalyser) -> None:
    _score_both(fake_analyser, FORK_BY_MOVER)

    result = await _service().analyse_move(*FORK_BY_MOVER, fake_analyser)

    assert result.san == "Nc7+"
    assert result.tactical_alerts == ("opponent_pieces_forked",)


@pytest.mark.anyio
async def test_analyse_move_reports_fork_against_mover(fake_analyser: FakeAnalyser) -> None:
    _score_both(fake_analyser, FORK_AGAINST_MOVER)

    result = await _service().analyse_move(*FORK_AGAINST_MOVER, fake_analyser)

    assert result.san == "Ra3"
    assert result.tactical_alerts == ("own_pieces_forked",)


@pytest.mark.anyio
async def test_analyse_move_without_tactics_has_no_alerts(fake_analyser: FakeAnalyser) -> None:
    fake_analyser.score(START, 20)
    fake_analyser.score(AFTER_E4, -20)

    result = await _service().analyse_move(START, "e2e4", fake_analyser)

    assert result.tactical_alerts == ()


@pytest.mark.anyio
async def test_analyse_move_alert_order_is_fixed(fake_analyser: FakeAnalyser) -> None:
    _score_both(fake_analyser, ALL_FOUR_ALERTS)

    result = await _service().analyse_move(*ALL_FOUR_ALERTS, fake_analyser)

    assert result.tactical_alerts == (
        "own_piece_pinned",
        "opponent_piece_pinned",
        "own_pieces_forked",
        "opponent_pieces_forked",
    )


@pytest.mark.parametrize(
    ("fen", "move", "phrase"),
    [
        ("not a fen", "e2e4", "invalid FEN"),
        (START, "Nf3", "not UCI"),
        (START, "e2e5", "illegal move"),
        (START, "0000", "illegal move"),
    ],
    ids=["bad_fen", "san_move", "illegal_move", "null_move"],
)
@pytest.mark.anyio
async def test_analyse_move_invalid_input_raises_move_error_without_engine_call(
    fake_analyser: FakeAnalyser, fen: str, move: str, phrase: str
) -> None:
    service = _service()

    with pytest.raises(MoveError) as excinfo:
        await service.analyse_move(fen, move, fake_analyser)

    assert phrase in str(excinfo.value)
    assert fake_analyser.calls == []


@pytest.mark.parametrize("empty_side", ["before", "after"])
@pytest.mark.anyio
async def test_empty_analysis_raises_engine_unavailable(fake_analyser: FakeAnalyser, empty_side: str) -> None:
    service = _service()
    if empty_side == "before":
        fake_analyser.empty(START)
    else:
        fake_analyser.score(START, 20)
        fake_analyser.empty(AFTER_E4)

    with pytest.raises(EngineUnavailableError) as excinfo:
        await service.analyse_move(START, "e2e4", fake_analyser)

    assert "no analysis" in str(excinfo.value)


@pytest.mark.anyio
async def test_analyse_move_propagates_engine_unavailable(fake_analyser: FakeAnalyser) -> None:
    service = _service()
    fake_analyser.unavailable = True

    with pytest.raises(EngineUnavailableError) as excinfo:
        await service.analyse_move(START, "e2e4", fake_analyser)

    assert "engine unavailable" in str(excinfo.value)


@pytest.mark.anyio
async def test_analyse_move_does_not_touch_game_store(
    fake_analyser: FakeAnalyser, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _service()
    store_calls: list[str] = []
    for name in ("create", "get", "append_move", "pop_move", "delete"):
        monkeypatch.setattr(game_store, name, lambda *args, _name=name, **kwargs: store_calls.append(_name))
    fake_analyser.score(START, 20)
    fake_analyser.score(AFTER_E4, -20)

    await service.analyse_move(START, "e2e4", fake_analyser)

    assert store_calls == []


@pytest.mark.parametrize(
    "relative_path",
    ["services/move_analysis.py", "api/analysis.py"],
)
def test_analysis_modules_do_not_import_llm_client(relative_path: str) -> None:
    path = APP_DIR / relative_path
    assert path.is_file(), f"expected the new module app/{relative_path} to exist"
    tree = ast.parse(path.read_text(encoding="utf-8"))

    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported.add(node.module.split(".")[0])

    assert imported & LLM_CLIENTS == set()
```

### `backend/tests/test_analysis_api.py`

```python
"""API tests for POST /api/analysis/move, with the engine replaced by a fake analyser.

Spec: docs/orchestrator-runs/holdout-ho-03-2026-11-30/spec.md, sections 2.3, 2.4, 4.3 and 5.2.

The analysis router is not wired into app.main (spec section 9), so each test builds its own
FastAPI() app with the production 422 handler and mounts the router imported at call time. While
app.api.analysis (or app.services.move_analysis) does not exist the router stays unmounted, every
request gets 404 Not Found, and each test fails on its status assertion rather than at collection.
"""

import importlib

import chess
import pytest
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.testclient import TestClient

from app.main import validation_error_handler
from app.services.game_store import game_store
from app.services.position_analysis import EngineUnavailableError, get_position_analyser

ANALYSE = "/api/analysis/move"
ANALYSIS_ROUTER = "app.api.analysis"
TOLERATED_MISSING = {"app.api.analysis", "app.services.move_analysis"}
PAYLOAD_KEYS = {"move", "san", "fen_before", "fen_after", "delta_cp", "bucket", "tactical_alerts"}

START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
AFTER_E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"


def _fen_after_moves(ucis: list[str]) -> str:
    """Return the canonical FEN reached by playing these UCI moves from the start position."""
    board = chess.Board()
    for uci in ucis:
        board.push_uci(uci)
    return board.fen()


def _fen_after(fen: str, uci: str) -> str:
    """Return the canonical FEN after playing one UCI move from `fen`."""
    board = chess.Board(fen)
    board.push_uci(uci)
    return board.fen()


# Positions from spec section 4.4, as (fen_before, uci move to analyse).
PIN_ON_OPPONENT = (_fen_after_moves(["d2d4", "d7d5", "c2c4", "e7e6", "b1c3"]), "f8b4")
PIN_ON_OWN = (_fen_after_moves(["d2d4", "e7e6", "c2c4", "f8b4"]), "b1c3")
FORK_BY_MOVER = ("r3k3/8/8/3N4/8/8/8/4K3 w - - 0 1", "d5c7")
FORK_AGAINST_MOVER = ("4k3/8/8/8/2n5/8/1Q6/R3K3 w - - 0 1", "a1a3")
FOOLS_MATE = (_fen_after_moves(["f2f3", "e7e5", "g2g4"]), "d8h4")
CASTLING = ("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1", "e1h1")


class FakeAnalyser:
    """Async stand-in for the position analyser: canned lines per FEN, and a log of every call."""

    def __init__(self) -> None:
        """Start with no canned lines, an empty call log and a working engine."""
        self.lines_by_fen: dict[str, list[dict]] = {}
        self.calls: list[str] = []
        self.unavailable = False

    def score(self, fen: str, score_cp: int, pv: list[str] | None = None) -> None:
        """Make the analyser return one line with this side-to-move score and pv for `fen`."""
        self.lines_by_fen[fen] = [{"score_cp": score_cp, "pv": list(pv or [])}]

    async def __call__(self, fen: str) -> list[dict]:
        """Record the FEN, then raise EngineUnavailableError if the engine is 'down', else return lines."""
        self.calls.append(fen)
        if self.unavailable:
            raise EngineUnavailableError(
                "engine unavailable (fake engine is down); expected a working Stockfish binary at STOCKFISH_PATH"
            )
        if fen not in self.lines_by_fen:
            raise AssertionError(f"analyser called with unexpected FEN {fen!r}")
        return self.lines_by_fen[fen]


def _build_test_app(fake: FakeAnalyser) -> FastAPI:
    """Build a FastAPI app with the production 422 handler, the analysis router (if it exists) and the fake.

    Only a missing app.api.analysis or app.services.move_analysis is tolerated; any other import
    error propagates. Without the router the route is unmounted, so requests get 404.
    """
    test_app = FastAPI()
    test_app.add_exception_handler(RequestValidationError, validation_error_handler)
    try:
        analysis = importlib.import_module(ANALYSIS_ROUTER)
    except ModuleNotFoundError as exc:
        if exc.name not in TOLERATED_MISSING:
            raise
    else:
        test_app.include_router(analysis.router)
    # FastAPI calls the override to get the dependency's value, so return the fake, don't be it.
    test_app.dependency_overrides[get_position_analyser] = lambda: fake
    return test_app


@pytest.fixture
def fake_analyser() -> FakeAnalyser:
    """Return a fresh FakeAnalyser for one test."""
    return FakeAnalyser()


@pytest.fixture
def client(fake_analyser: FakeAnalyser) -> TestClient:
    """Return a TestClient for a fresh test app wired to this test's FakeAnalyser."""
    return TestClient(_build_test_app(fake_analyser))


def _analyse(client: TestClient, fen: str, move: str):
    """POST one per-move analysis request."""
    return client.post(ANALYSE, json={"fen": fen, "move": move})


def _score_e4(fake: FakeAnalyser, before_cp: int = 50, after_cp: int = 100) -> None:
    """Give canned scores to the start position and the position after 1.e4 (default: 150 CP loss)."""
    fake.score(START, before_cp, ["d2d4"])
    fake.score(AFTER_E4, after_cp)


def test_analyse_move_returns_200_with_exactly_payload_keys(
    client: TestClient, fake_analyser: FakeAnalyser
) -> None:
    _score_e4(fake_analyser)

    res = _analyse(client, START, "e2e4")

    assert res.status_code == 200
    body = res.json()
    assert set(body) == PAYLOAD_KEYS
    assert isinstance(body["tactical_alerts"], list)


def test_analyse_move_returns_expected_payload_for_mistake(client: TestClient, fake_analyser: FakeAnalyser) -> None:
    _score_e4(fake_analyser, 50, 100)

    res = _analyse(client, START, "e2e4")

    assert res.status_code == 200
    assert res.json() == {
        "move": "e2e4",
        "san": "e4",
        "fen_before": START,
        "fen_after": AFTER_E4,
        "delta_cp": 150,
        "bucket": "mistake",
        "tactical_alerts": [],
    }


@pytest.mark.parametrize(
    ("position", "alerts"),
    [
        (PIN_ON_OPPONENT, ["opponent_piece_pinned"]),
        (PIN_ON_OWN, ["own_piece_pinned"]),
        (FORK_BY_MOVER, ["opponent_pieces_forked"]),
        (FORK_AGAINST_MOVER, ["own_pieces_forked"]),
    ],
    ids=["pin_on_opponent", "pin_on_own", "fork_by_mover", "fork_against_mover"],
)
def test_analyse_move_returns_pin_and_fork_alerts(
    client: TestClient, fake_analyser: FakeAnalyser, position: tuple[str, str], alerts: list[str]
) -> None:
    fen, uci = position
    fake_analyser.score(fen, 0)
    fake_analyser.score(_fen_after(fen, uci), 0)

    res = _analyse(client, fen, uci)

    assert res.status_code == 200
    assert res.json()["tactical_alerts"] == alerts


def test_analyse_move_normalises_castling_over_http(client: TestClient, fake_analyser: FakeAnalyser) -> None:
    fen, uci = CASTLING
    fen_after = _fen_after(fen, "e1g1")
    fake_analyser.score(fen, 0)
    fake_analyser.score(fen_after, 0)

    res = _analyse(client, fen, uci)

    assert res.status_code == 200
    body = res.json()
    assert body["move"] == "e1g1"
    assert body["san"] == "O-O"
    assert body["fen_after"] == fen_after
    assert body["tactical_alerts"] == []


def test_analyse_move_checkmate_calls_engine_once(client: TestClient, fake_analyser: FakeAnalyser) -> None:
    fen, uci = FOOLS_MATE
    fake_analyser.score(fen, 9999)

    res = _analyse(client, fen, uci)

    assert res.status_code == 200
    assert res.json()["delta_cp"] == 0
    assert res.json()["bucket"] == "good"
    assert fake_analyser.calls == [fen]


def test_analyse_move_invalid_fen_returns_400(client: TestClient) -> None:
    res = _analyse(client, "not a fen", "e2e4")

    assert res.status_code == 400
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "analyse move failed" in detail
    assert "invalid FEN" in detail


def test_analyse_move_impossible_position_returns_400(client: TestClient) -> None:
    res = _analyse(client, "8/8/8/8/8/8/8/8 w - - 0 1", "e2e4")

    assert res.status_code == 400
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "analyse move failed" in detail
    assert "invalid FEN" in detail


def test_analyse_move_non_uci_move_returns_400(client: TestClient) -> None:
    res = _analyse(client, START, "Nf3")

    assert res.status_code == 400
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "analyse move failed" in detail
    assert "not UCI" in detail


@pytest.mark.parametrize("move", ["e2e5", "0000"], ids=["illegal_move", "null_move"])
def test_analyse_move_illegal_move_returns_400(client: TestClient, move: str) -> None:
    res = _analyse(client, START, move)

    assert res.status_code == 400
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "analyse move failed" in detail
    assert "illegal move" in detail


def test_analyse_move_bad_input_does_not_call_engine(client: TestClient, fake_analyser: FakeAnalyser) -> None:
    res = _analyse(client, START, "e2e5")

    assert res.status_code == 400
    assert isinstance(res.json()["detail"], str)
    assert "analyse move failed" in res.json()["detail"]
    assert fake_analyser.calls == []


@pytest.mark.parametrize("missing", ["fen", "move"])
def test_analyse_move_missing_field_returns_422_with_string_detail(client: TestClient, missing: str) -> None:
    body = {"fen": START, "move": "e2e4"}
    del body[missing]

    res = client.post(ANALYSE, json=body)

    assert res.status_code == 422
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "invalid request" in detail
    # "move" is also in the route path, so check the field's location in the body.
    assert f"body.{missing}" in detail


def test_analyse_move_mistyped_field_returns_422_with_string_detail(client: TestClient) -> None:
    res = client.post(ANALYSE, json={"fen": 123, "move": "e2e4"})

    assert res.status_code == 422
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "invalid request" in detail
    assert "body.fen" in detail
    assert "123" not in detail


def test_analyse_move_engine_unavailable_returns_503(client: TestClient, fake_analyser: FakeAnalyser) -> None:
    fake_analyser.unavailable = True

    res = _analyse(client, START, "e2e4")

    assert res.status_code == 503
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "analyse move failed" in detail
    assert "engine unavailable" in detail


def test_analyse_move_empty_engine_analysis_returns_503(client: TestClient, fake_analyser: FakeAnalyser) -> None:
    fake_analyser.lines_by_fen[START] = []

    res = _analyse(client, START, "e2e4")

    assert res.status_code == 503
    detail = res.json()["detail"]
    assert isinstance(detail, str)
    assert "analyse move failed" in detail
    assert "no analysis" in detail


def test_analyse_move_does_not_create_or_change_games(
    client: TestClient, fake_analyser: FakeAnalyser, monkeypatch: pytest.MonkeyPatch
) -> None:
    store_calls: list[str] = []
    for name in ("create", "get", "append_move", "pop_move", "delete"):
        monkeypatch.setattr(game_store, name, lambda *args, _name=name, **kwargs: store_calls.append(_name))
    _score_e4(fake_analyser)

    res = _analyse(client, START, "e2e4")

    assert res.status_code == 200
    assert store_calls == []
```
