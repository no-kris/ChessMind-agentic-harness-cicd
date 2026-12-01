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
