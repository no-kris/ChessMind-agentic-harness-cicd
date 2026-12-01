import dataclasses

import chess
import pytest

from app.services.forks import Fork, find_forks
from app.services.tactics import TacticsError

KNIGHT_FORK_FEN = "k7/2r5/5q2/3N4/8/8/8/7K w - - 0 1"
KNIGHT_FORK_EXPECTED = [Fork("d5", "white", "knight", ("f6", "c7"), ("queen", "rook"))]
THREE_TARGET_FEN = "k7/2r1q3/5b2/3N4/8/8/8/7K w - - 0 1"
BOTH_SIDES_FEN_WHITE_TO_MOVE = "7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 w - - 0 1"
BOTH_SIDES_FEN_BLACK_TO_MOVE = "7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 b - - 0 1"
BOTH_SIDES_EXPECTED = [
    Fork("d3", "black", "pawn", ("c2", "e2"), ("rook", "bishop")),
    Fork("e5", "white", "knight", ("g6", "d7"), ("bishop", "rook")),
]


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            KNIGHT_FORK_FEN,
            KNIGHT_FORK_EXPECTED,
            id="knight-forks-rook-and-queen",
        ),
        pytest.param(
            "r3k3/2N5/8/8/8/8/8/7K b - - 0 1",
            [Fork("c7", "white", "knight", ("a8", "e8"), ("rook", "king"))],
            id="knight-royal-fork",
        ),
        pytest.param(
            THREE_TARGET_FEN,
            [Fork("d5", "white", "knight", ("f6", "c7", "e7"), ("bishop", "rook", "queen"))],
            id="knight-three-targets",
        ),
        pytest.param(
            "7k/8/8/3n1b2/4P3/8/8/K7 w - - 0 1",
            [Fork("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))],
            id="white-pawn-fork",
        ),
        pytest.param(
            "k7/8/8/3p4/2R1N3/8/8/7K w - - 0 1",
            [Fork("d5", "black", "pawn", ("c4", "e4"), ("rook", "knight"))],
            id="black-pawn-fork",
        ),
        pytest.param(
            "7k/3n4/8/8/3R2b1/8/8/K7 w - - 0 1",
            [Fork("d4", "white", "rook", ("g4", "d7"), ("bishop", "knight"))],
            id="rook-fork-file-and-rank",
        ),
        pytest.param(
            "7k/8/8/R3q3/8/8/7K/8 w - - 0 1",
            [Fork("e5", "black", "queen", ("h2", "a5"), ("king", "rook"))],
            id="queen-fork-rank-and-diagonal",
        ),
    ],
)
def test_fork_is_reported_with_forker_and_all_targets(fen, expected):
    """A fork is reported with its forker square, color, piece and every target."""
    result = find_forks(fen)

    assert result == expected


def test_target_squares_are_ordered_by_square_index_not_by_name():
    """Targets are ordered by square index (f6 before c7 before e7), not by name."""
    result = find_forks(THREE_TARGET_FEN)

    assert result[0].target_squares == ("f6", "c7", "e7")
    assert result[0].target_pieces == ("bishop", "rook", "queen")


def test_forks_of_one_color_are_ordered_by_forker_square_index_not_name():
    """Two white forks are ordered by forker index (b1 before a2), not name or first target."""
    result = find_forks("7k/8/8/8/1b6/b7/N2n4/1Nn4K w - - 0 1")

    assert result == [
        Fork("b1", "white", "knight", ("d2", "a3"), ("knight", "bishop")),
        Fork("a2", "white", "knight", ("c1", "b4"), ("knight", "bishop")),
    ]


def test_forks_for_both_sides_are_ordered_by_forker_square_not_by_color():
    """Forks for both colors are reported, ordered by forker square (black d3 before white e5)."""
    result = find_forks(BOTH_SIDES_FEN_WHITE_TO_MOVE)

    assert result == BOTH_SIDES_EXPECTED


def test_result_does_not_depend_on_side_to_move():
    """The same position with Black to move gives the same forks."""
    result = find_forks(BOTH_SIDES_FEN_BLACK_TO_MOVE)

    assert result == BOTH_SIDES_EXPECTED


def test_slider_attacks_stop_at_the_first_piece_on_each_line():
    """A rook does not attack the bishop behind the knight on its rank (no x-ray)."""
    result = find_forks("7k/r7/8/8/R2n2b1/8/8/K7 w - - 0 1")

    assert result == [Fork("a4", "white", "rook", ("d4", "a7"), ("knight", "rook"))]


def test_pinned_forker_is_still_reported():
    """A forker absolutely pinned to its own king is still reported."""
    fen = "k3r3/8/3q4/6b1/4N3/8/8/4K3 w - - 0 1"
    assert chess.Board(fen).is_pinned(chess.WHITE, chess.E4)

    result = find_forks(fen)

    assert result == [Fork("e4", "white", "knight", ("g5", "d6"), ("bishop", "queen"))]


def test_defended_targets_still_count():
    """Targets defended by their own side still count as fork targets."""
    fen = "7k/8/4p3/3n1b2/4P3/8/8/K7 w - - 0 1"
    board = chess.Board(fen)
    assert board.is_attacked_by(chess.BLACK, chess.D5)
    assert board.is_attacked_by(chess.BLACK, chess.F5)

    result = find_forks(fen)

    assert result == [Fork("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))]


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(
            "7k/r5n1/8/8/3B4/8/8/4K3 w - - 0 1",
            id="bishop-is-not-a-forker",
        ),
        pytest.param(
            "7k/8/8/3n1n2/4K3/8/8/8 w - - 0 1",
            id="king-is-not-a-forker",
        ),
        pytest.param(
            "7k/8/3p4/8/3R2p1/8/8/K7 w - - 0 1",
            id="pawns-are-not-targets",
        ),
        pytest.param(
            "7k/8/3p4/8/3R2b1/8/8/K7 w - - 0 1",
            id="pawn-and-piece-is-one-target",
        ),
        pytest.param(
            "k7/2R5/5Q2/3N4/8/8/8/7K w - - 0 1",
            id="own-pieces-are-not-targets",
        ),
        pytest.param(
            "7k/8/8/8/4P3/3n1b2/8/K7 w - - 0 1",
            id="pawn-does-not-attack-backwards",
        ),
    ],
)
def test_position_without_qualifying_fork_returns_no_forks(fen):
    """Attack patterns that look like forks but do not qualify give no result."""
    result = find_forks(fen)

    assert result == []


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            id="start-position",
        ),
        pytest.param(
            "4k3/8/8/8/8/8/8/4K3 w - - 0 1",
            id="bare-kings",
        ),
    ],
)
def test_position_without_forks_returns_empty_list(fen):
    """A position with no forks returns an empty list, not None."""
    result = find_forks(fen)

    assert isinstance(result, list)
    assert result == []


def test_fork_is_frozen_dataclass_with_documented_fields():
    """Fork is a frozen dataclass with the five fields in the documented order."""
    result = find_forks(KNIGHT_FORK_FEN)

    assert [f.name for f in dataclasses.fields(Fork)] == [
        "forker_square",
        "forker_color",
        "forker_piece",
        "target_squares",
        "target_pieces",
    ]
    assert result[0].forker_square == "d5"
    assert result[0].forker_color == "white"
    assert result[0].forker_piece == "knight"
    assert result[0].target_squares == ("f6", "c7")
    assert result[0].target_pieces == ("queen", "rook")
    assert isinstance(result[0].target_squares, tuple)
    assert isinstance(result[0].target_pieces, tuple)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result[0].forker_square = "e5"


def test_each_call_returns_a_new_list():
    """Mutating a returned list does not affect the next call's result."""
    first = find_forks(KNIGHT_FORK_FEN)
    first.clear()

    second = find_forks(KNIGHT_FORK_FEN)

    assert second is not first
    assert second == [Fork("d5", "white", "knight", ("f6", "c7"), ("queen", "rook"))]


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("not a fen", id="garbage"),
        pytest.param("", id="empty"),
        pytest.param("8/8/8/8/8/8/8/8 w - - 0 1", id="no-kings"),
        pytest.param("4k3/8/8/8/8/8/8/4R1K1 w - - 0 1", id="opposite-side-in-check"),
    ],
)
def test_invalid_fen_raises_tactics_error(fen):
    """Unparseable FENs and invalid positions raise TacticsError naming the input."""
    with pytest.raises(TacticsError) as exc_info:
        find_forks(fen)

    message = str(exc_info.value)
    assert "invalid FEN" in message
    assert repr(fen) in message
    assert "expected" in message
    assert not str(exc_info.value).startswith("find forks failed")


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("not a fen", id="garbage"),
        pytest.param("", id="empty"),
    ],
)
def test_unparseable_fen_error_chains_the_original_value_error(fen):
    """A parse failure is raised from the original python-chess ValueError."""
    with pytest.raises(TacticsError) as exc_info:
        find_forks(fen)

    assert isinstance(exc_info.value.__cause__, ValueError)
    assert not isinstance(exc_info.value.__cause__, TacticsError)


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("8/8/8/8/8/8/8/8 w - - 0 1", id="no-kings"),
        pytest.param("4k3/8/8/8/8/8/8/4R1K1 w - - 0 1", id="opposite-side-in-check"),
    ],
)
def test_illegal_position_error_has_no_chained_cause(fen):
    """An illegal-position error is not chained to another exception."""
    with pytest.raises(TacticsError) as exc_info:
        find_forks(fen)

    assert exc_info.value.__cause__ is None
