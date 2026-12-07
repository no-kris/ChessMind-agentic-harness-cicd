import dataclasses

import pytest

from app.services.file_control import (
    MajorPiecePosition,
    OpenFile,
    find_major_piece_positions,
    find_open_files,
)
from app.services.tactics import TacticsError

OPEN_E_WHITE_ROOK = "6k1/pppp1ppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1"
OPEN_E_CONTESTED = "6k1/ppppqppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1"
SEMI_OPEN_E_FOR_WHITE = "6k1/pppppppp/8/8/8/8/PPPP1PPP/4R1K1 w - - 0 1"
SEMI_OPEN_E_FOR_BLACK = "4r1k1/pppp1ppp/8/8/8/8/PPPPPPPP/6K1 w - - 0 1"
DOUBLED_ROOKS_OPEN_E = "6k1/pppp1ppp/8/8/8/8/PPPPRPPP/4R1K1 w - - 0 1"
ROOK_BEHIND_OWN_PAWN = "6k1/1ppppppp/8/8/8/8/PPPPPPPP/R5K1 w - - 0 1"
MIXED_WHITE_TO_MOVE = "3q2k1/pp3ppp/8/4p3/3P4/2rQ4/PP3PPP/4R1K1 w - - 0 1"
MIXED_BLACK_TO_MOVE = "3q2k1/pp3ppp/8/4p3/3P4/2rQ4/PP3PPP/4R1K1 b - - 0 1"
START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
BARE_KINGS = "4k3/8/8/8/8/8/8/4K3 w - - 0 1"
MINOR_PIECES_ONLY = "4k3/8/8/8/8/8/8/1NB1KBN1 w - - 0 1"

OPEN_E_WHITE_ROOK_OPEN_FILES = [OpenFile("e", "open", ("white", "black"), "white")]
OPEN_E_WHITE_ROOK_MAJOR_PIECES = [MajorPiecePosition("e1", "white", "rook", "open")]

MIXED_OPEN_FILES = [
    OpenFile("c", "open", ("white", "black"), "black"),
    OpenFile("d", "semi_open", ("black",), "black"),
    OpenFile("e", "semi_open", ("white",), "white"),
]
MIXED_MAJOR_PIECES = [
    MajorPiecePosition("e1", "white", "rook", "semi_open"),
    MajorPiecePosition("c3", "black", "rook", "open"),
    MajorPiecePosition("d3", "white", "queen", "closed"),
    MajorPiecePosition("d8", "black", "queen", "semi_open"),
]

UNPARSEABLE_FENS = [
    pytest.param("not a fen", id="garbage"),
    pytest.param("", id="empty"),
]
ILLEGAL_POSITION_FENS = [
    pytest.param("8/8/8/8/8/8/8/8 w - - 0 1", id="no-kings"),
    pytest.param("4k3/8/8/8/8/8/8/4R1K1 w - - 0 1", id="opposite-side-in-check"),
]
PUBLIC_FUNCTIONS = [
    pytest.param(find_open_files, id="find-open-files"),
    pytest.param(find_major_piece_positions, id="find-major-piece-positions"),
]


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            OPEN_E_WHITE_ROOK,
            [OpenFile("e", "open", ("white", "black"), "white")],
            id="open-file-controlled-by-white-rook",
        ),
        pytest.param(
            OPEN_E_CONTESTED,
            [OpenFile("e", "open", ("white", "black"), "contested")],
            id="open-file-contested-by-rook-and-queen",
        ),
        pytest.param(
            SEMI_OPEN_E_FOR_WHITE,
            [OpenFile("e", "semi_open", ("white",), "white")],
            id="semi-open-for-white-controlled-by-white-rook",
        ),
        pytest.param(
            SEMI_OPEN_E_FOR_BLACK,
            [OpenFile("e", "semi_open", ("black",), "black")],
            id="semi-open-for-black-controlled-by-black-rook",
        ),
        pytest.param(
            DOUBLED_ROOKS_OPEN_E,
            [OpenFile("e", "open", ("white", "black"), "white")],
            id="doubled-rooks-give-one-file-entry",
        ),
    ],
)
def test_open_or_semi_open_file_is_reported_with_controller(fen, expected):
    """An open or semi-open file is reported with its status, eligible colors and controller."""
    result = find_open_files(fen)

    assert result == expected


def test_major_piece_of_side_with_own_pawn_on_file_does_not_control_it():
    """A white rook behind its own a-pawn does not control the file semi-open for Black."""
    result = find_open_files(ROOK_BEHIND_OWN_PAWN)

    assert result == [OpenFile("a", "semi_open", ("black",), None)]


def test_mixed_position_reports_each_open_and_semi_open_file_in_file_order():
    """Every open and semi-open file is reported, ordered from the a-file to the h-file."""
    result = find_open_files(MIXED_WHITE_TO_MOVE)

    assert result == MIXED_OPEN_FILES


def test_open_files_do_not_depend_on_side_to_move():
    """The same position with Black to move gives the same open files."""
    result = find_open_files(MIXED_BLACK_TO_MOVE)

    assert result == MIXED_OPEN_FILES


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(BARE_KINGS, id="bare-kings"),
        pytest.param(MINOR_PIECES_ONLY, id="minor-pieces-only"),
    ],
)
def test_pawnless_position_reports_all_eight_files_open_and_uncontrolled(fen):
    """With no pawns every file is open; kings and minor pieces never control a file."""
    result = find_open_files(fen)

    assert result == [
        OpenFile("a", "open", ("white", "black"), None),
        OpenFile("b", "open", ("white", "black"), None),
        OpenFile("c", "open", ("white", "black"), None),
        OpenFile("d", "open", ("white", "black"), None),
        OpenFile("e", "open", ("white", "black"), None),
        OpenFile("f", "open", ("white", "black"), None),
        OpenFile("g", "open", ("white", "black"), None),
        OpenFile("h", "open", ("white", "black"), None),
    ]


def test_start_position_has_no_open_files():
    """In the start position every file is closed, so the result is an empty list."""
    result = find_open_files(START)

    assert isinstance(result, list)
    assert result == []


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            OPEN_E_WHITE_ROOK,
            [MajorPiecePosition("e1", "white", "rook", "open")],
            id="rook-on-open-file",
        ),
        pytest.param(
            OPEN_E_CONTESTED,
            [
                MajorPiecePosition("e1", "white", "rook", "open"),
                MajorPiecePosition("e7", "black", "queen", "open"),
            ],
            id="rook-and-queen-on-open-file",
        ),
        pytest.param(
            SEMI_OPEN_E_FOR_WHITE,
            [MajorPiecePosition("e1", "white", "rook", "semi_open")],
            id="white-rook-on-semi-open-file",
        ),
        pytest.param(
            SEMI_OPEN_E_FOR_BLACK,
            [MajorPiecePosition("e8", "black", "rook", "semi_open")],
            id="black-rook-on-semi-open-file",
        ),
        pytest.param(
            ROOK_BEHIND_OWN_PAWN,
            [MajorPiecePosition("a1", "white", "rook", "closed")],
            id="rook-behind-own-pawn-is-closed",
        ),
        pytest.param(
            DOUBLED_ROOKS_OPEN_E,
            [
                MajorPiecePosition("e1", "white", "rook", "open"),
                MajorPiecePosition("e2", "white", "rook", "open"),
            ],
            id="doubled-rooks-both-reported",
        ),
    ],
)
def test_major_piece_is_reported_with_its_file_status(fen, expected):
    """Each rook and queen is reported with its file status from its own side's view."""
    result = find_major_piece_positions(fen)

    assert result == expected


def test_major_pieces_are_ordered_by_square_index_not_by_color_or_name():
    """Major pieces are ordered by square index (e1, c3, d3, d8), not by color or name."""
    result = find_major_piece_positions(MIXED_WHITE_TO_MOVE)

    assert result == MIXED_MAJOR_PIECES


def test_major_piece_positions_do_not_depend_on_side_to_move():
    """The same position with Black to move gives the same major-piece positions."""
    result = find_major_piece_positions(MIXED_BLACK_TO_MOVE)

    assert result == MIXED_MAJOR_PIECES


def test_start_position_major_pieces_are_all_on_closed_files():
    """In the start position every rook and queen stands on a closed file."""
    result = find_major_piece_positions(START)

    assert result == [
        MajorPiecePosition("a1", "white", "rook", "closed"),
        MajorPiecePosition("d1", "white", "queen", "closed"),
        MajorPiecePosition("h1", "white", "rook", "closed"),
        MajorPiecePosition("a8", "black", "rook", "closed"),
        MajorPiecePosition("d8", "black", "queen", "closed"),
        MajorPiecePosition("h8", "black", "rook", "closed"),
    ]


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param(BARE_KINGS, id="bare-kings"),
        pytest.param(MINOR_PIECES_ONLY, id="minor-pieces-only"),
    ],
)
def test_position_without_major_pieces_returns_empty_list(fen):
    """A position with no rooks or queens returns an empty list, not None."""
    result = find_major_piece_positions(fen)

    assert isinstance(result, list)
    assert result == []


def test_open_file_is_frozen_dataclass_with_documented_fields():
    """OpenFile is a frozen dataclass with the four fields in the documented order."""
    result = find_open_files(OPEN_E_WHITE_ROOK)

    assert [f.name for f in dataclasses.fields(OpenFile)] == [
        "file",
        "file_status",
        "open_for",
        "controlled_by",
    ]
    assert result[0].file == "e"
    assert result[0].file_status == "open"
    assert result[0].open_for == ("white", "black")
    assert isinstance(result[0].open_for, tuple)
    assert result[0].controlled_by == "white"
    with pytest.raises(dataclasses.FrozenInstanceError):
        result[0].file = "d"


def test_major_piece_position_is_frozen_dataclass_with_documented_fields():
    """MajorPiecePosition is a frozen dataclass with the four fields in the documented order."""
    result = find_major_piece_positions(OPEN_E_WHITE_ROOK)

    assert [f.name for f in dataclasses.fields(MajorPiecePosition)] == [
        "square",
        "color",
        "piece",
        "file_status",
    ]
    assert result[0].square == "e1"
    assert result[0].color == "white"
    assert result[0].piece == "rook"
    assert result[0].file_status == "open"
    with pytest.raises(dataclasses.FrozenInstanceError):
        result[0].square = "d1"


@pytest.mark.parametrize(
    ("fn", "expected"),
    [
        pytest.param(find_open_files, OPEN_E_WHITE_ROOK_OPEN_FILES, id="find-open-files"),
        pytest.param(
            find_major_piece_positions,
            OPEN_E_WHITE_ROOK_MAJOR_PIECES,
            id="find-major-piece-positions",
        ),
    ],
)
def test_each_call_returns_a_new_list(fn, expected):
    """Mutating a returned list does not affect the next call's result."""
    first = fn(OPEN_E_WHITE_ROOK)
    first.clear()

    second = fn(OPEN_E_WHITE_ROOK)

    assert second is not first
    assert second == expected


@pytest.mark.parametrize("fen", UNPARSEABLE_FENS + ILLEGAL_POSITION_FENS)
@pytest.mark.parametrize("fn", PUBLIC_FUNCTIONS)
def test_invalid_fen_raises_tactics_error(fn, fen):
    """Unparseable FENs and invalid positions raise the shared TacticsError naming the input."""
    with pytest.raises(TacticsError) as exc_info:
        fn(fen)

    assert type(exc_info.value) is TacticsError
    message = str(exc_info.value)
    assert message.startswith("invalid FEN")
    assert repr(fen) in message
    assert "expected" in message


@pytest.mark.parametrize("fen", UNPARSEABLE_FENS)
@pytest.mark.parametrize("fn", PUBLIC_FUNCTIONS)
def test_unparseable_fen_error_chains_the_original_value_error(fn, fen):
    """A parse failure is raised from the original python-chess ValueError."""
    with pytest.raises(TacticsError) as exc_info:
        fn(fen)

    assert isinstance(exc_info.value.__cause__, ValueError)
    assert not isinstance(exc_info.value.__cause__, TacticsError)


@pytest.mark.parametrize("fen", ILLEGAL_POSITION_FENS)
@pytest.mark.parametrize("fn", PUBLIC_FUNCTIONS)
def test_illegal_position_error_has_no_chained_cause(fn, fen):
    """An illegal-position error is not chained to another exception."""
    with pytest.raises(TacticsError) as exc_info:
        fn(fen)

    assert exc_info.value.__cause__ is None
