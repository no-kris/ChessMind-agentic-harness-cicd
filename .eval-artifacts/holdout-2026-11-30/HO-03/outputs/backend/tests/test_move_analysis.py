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
