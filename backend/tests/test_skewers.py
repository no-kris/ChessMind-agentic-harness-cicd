import dataclasses

import pytest

from app.services.skewers import Skewer, find_skewers
from app.services.tactics import TacticsError

ROOK_SKEWERS_QUEEN_FEN = "7k/8/8/8/R2q2r1/8/8/7K w - - 0 1"
ROOK_SKEWERS_QUEEN_EXPECTED = [Skewer("a4", "white", "rook", "d4", "queen", "g4", "rook")]
BOTH_COLORS_FEN_WHITE_TO_MOVE = "7k/R2q2n1/8/8/8/8/1r2Q1R1/7K w - - 0 1"
BOTH_COLORS_FEN_BLACK_TO_MOVE = "7k/R2q2n1/8/8/8/8/1r2Q1R1/7K b - - 0 1"
BOTH_COLORS_EXPECTED = [
    Skewer("b2", "black", "rook", "e2", "queen", "g2", "rook"),
    Skewer("a7", "white", "rook", "d7", "queen", "g7", "knight"),
]


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            "4q3/8/8/4k3/8/8/8/K3R3 b - - 0 1",
            [Skewer("e1", "white", "rook", "e5", "king", "e8", "queen")],
            id="rook-skewers-king-to-queen-on-file",
        ),
        pytest.param(
            "7k/1b6/8/3K4/8/5R2/8/8 w - - 0 1",
            [Skewer("b7", "black", "bishop", "d5", "king", "f3", "rook")],
            id="bishop-skewers-king-to-rook",
        ),
        pytest.param(
            ROOK_SKEWERS_QUEEN_FEN,
            ROOK_SKEWERS_QUEEN_EXPECTED,
            id="rook-skewers-queen-to-rook-on-rank",
        ),
        pytest.param(
            "8/7k/8/4n3/8/2r5/8/Q6K w - - 0 1",
            [Skewer("a1", "white", "queen", "c3", "rook", "e5", "knight")],
            id="queen-skewers-rook-to-knight-on-diagonal",
        ),
        pytest.param(
            "6k1/8/8/1B2Q2r/8/8/8/K7 w - - 0 1",
            [Skewer("h5", "black", "rook", "e5", "queen", "b5", "bishop")],
            id="black-rook-skewers-queen-to-bishop",
        ),
    ],
)
def test_skewer_is_reported_with_skewerer_front_and_rear(fen, expected):
    """A skewer is reported with its skewerer, front piece and rear piece."""
    result = find_skewers(fen)

    assert result == expected


def test_rear_is_the_first_piece_behind_the_front():
    """The rear is the first piece behind the front (e4 knight), not a later one (g4 rook)."""
    result = find_skewers("7k/8/8/8/R1q1n1r1/8/8/7K w - - 0 1")

    assert result == [Skewer("a4", "white", "rook", "c4", "queen", "e4", "knight")]


def test_skewers_of_one_slider_are_ordered_by_front_square_index_not_name():
    """One queen's skewers are ordered by front index (f4 before c7), not by name."""
    result = find_skewers("1n6/2r4k/8/4Q3/5r2/6n1/8/K7 w - - 0 1")

    assert result == [
        Skewer("e5", "white", "queen", "f4", "rook", "g3", "knight"),
        Skewer("e5", "white", "queen", "c7", "rook", "b8", "knight"),
    ]


def test_skewers_are_ordered_by_skewerer_square_index_not_by_color_or_name():
    """Skewers of both colors are ordered by skewerer index (black b2 before white a7)."""
    result = find_skewers(BOTH_COLORS_FEN_WHITE_TO_MOVE)

    assert result == BOTH_COLORS_EXPECTED


def test_result_does_not_depend_on_side_to_move():
    """The same position with Black to move gives the same skewers."""
    result = find_skewers(BOTH_COLORS_FEN_BLACK_TO_MOVE)

    assert result == BOTH_COLORS_EXPECTED


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(
            "7k/8/8/8/R2n2q1/8/8/7K w - - 0 1",
            id="front-less-valuable-is-a-pin",
        ),
        pytest.param(
            "7k/8/8/8/R2r2r1/8/8/7K w - - 0 1",
            id="equal-value-rooks",
        ),
        pytest.param(
            "7k/8/8/8/R2b2n1/8/8/7K w - - 0 1",
            id="equal-value-minor-pieces",
        ),
        pytest.param(
            "7k/8/8/8/R2q2p1/8/8/7K w - - 0 1",
            id="rear-is-a-pawn",
        ),
        pytest.param(
            "7k/8/8/8/R2Q2n1/8/8/7K b - - 0 1",
            id="front-is-own-piece",
        ),
        pytest.param(
            "7k/8/8/8/R2q2N1/8/8/7K w - - 0 1",
            id="rear-is-own-piece",
        ),
        pytest.param(
            "7k/8/8/8/B2q2r1/8/8/7K w - - 0 1",
            id="bishop-on-a-rank",
        ),
    ],
)
def test_line_without_qualifying_skewer_returns_no_skewers(fen):
    """Lines that look like skewers but do not qualify give no result."""
    result = find_skewers(fen)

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
def test_position_without_skewers_returns_empty_list(fen):
    """A position with no skewers returns an empty list, not None."""
    result = find_skewers(fen)

    assert isinstance(result, list)
    assert result == []


def test_skewer_is_frozen_dataclass_with_documented_fields():
    """Skewer is a frozen dataclass with the seven fields in the documented order."""
    result = find_skewers(ROOK_SKEWERS_QUEEN_FEN)

    assert [f.name for f in dataclasses.fields(Skewer)] == [
        "skewerer_square",
        "skewerer_color",
        "skewerer_piece",
        "front_square",
        "front_piece",
        "rear_square",
        "rear_piece",
    ]
    assert result[0].skewerer_square == "a4"
    assert result[0].skewerer_color == "white"
    assert result[0].skewerer_piece == "rook"
    assert result[0].front_square == "d4"
    assert result[0].front_piece == "queen"
    assert result[0].rear_square == "g4"
    assert result[0].rear_piece == "rook"
    with pytest.raises(dataclasses.FrozenInstanceError):
        result[0].front_square = "e4"


def test_each_call_returns_a_new_list():
    """Mutating a returned list does not affect the next call's result."""
    first = find_skewers(ROOK_SKEWERS_QUEEN_FEN)
    first.clear()

    second = find_skewers(ROOK_SKEWERS_QUEEN_FEN)

    assert second is not first
    assert second == [Skewer("a4", "white", "rook", "d4", "queen", "g4", "rook")]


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
    """Unparseable FENs and invalid positions raise the shared TacticsError naming the input."""
    with pytest.raises(TacticsError) as exc_info:
        find_skewers(fen)

    assert type(exc_info.value) is TacticsError
    message = str(exc_info.value)
    assert "invalid FEN" in message
    assert repr(fen) in message
    assert "expected" in message
    assert not message.startswith("find skewers failed")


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
        find_skewers(fen)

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
        find_skewers(fen)

    assert exc_info.value.__cause__ is None
