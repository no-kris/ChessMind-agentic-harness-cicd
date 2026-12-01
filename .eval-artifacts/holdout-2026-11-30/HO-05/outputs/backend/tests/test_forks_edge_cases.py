"""Edge cases for app.services.forks.find_forks not covered by test_forks.py.

Covers two open review gaps:
- one enemy piece targeted by two distinct forks at once;
- exact TacticsError class on invalid input, plus bare-king,
  7th/2nd-rank pawn and a/h-file edge-pawn positions.

Expected values are derived by hand from board geometry, not from the implementation.
"""

import pytest

from app.services.forks import Fork, find_forks
from app.services.tactics import TacticsError


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            "k7/8/6b1/1r1q4/5N2/2N5/8/K7 w - - 0 1",
            [
                Fork("c3", "white", "knight", ("b5", "d5"), ("rook", "queen")),
                Fork("f4", "white", "knight", ("d5", "g6"), ("queen", "bishop")),
            ],
            id="two-knights-share-the-queen",
        ),
        pytest.param(
            "7k/8/8/3n1b2/4P3/K7/8/3R3r w - - 0 1",
            [
                Fork("d1", "white", "rook", ("h1", "d5"), ("rook", "knight")),
                Fork("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop")),
            ],
            id="rook-and-pawn-share-the-knight",
        ),
    ],
)
def test_one_target_attacked_by_two_forkers_appears_in_both_forks(fen, expected):
    """A piece hit by two different forkers is listed as a target in each fork."""
    result = find_forks(fen)

    assert result == expected


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            "3r1n1k/4P3/8/8/8/8/8/K7 w - - 0 1",
            [Fork("e7", "white", "pawn", ("d8", "f8"), ("rook", "knight"))],
            id="white-pawn-on-7th-forks-back-rank",
        ),
        pytest.param(
            "k7/8/8/8/8/7K/3p4/2R1Q3 w - - 0 1",
            [Fork("d2", "black", "pawn", ("c1", "e1"), ("rook", "queen"))],
            id="black-pawn-on-2nd-forks-back-rank",
        ),
        pytest.param(
            "7k/8/8/8/8/3n1b2/4P3/K7 w - - 0 1",
            [Fork("e2", "white", "pawn", ("d3", "f3"), ("knight", "bishop"))],
            id="white-pawn-on-home-rank-forks-3rd-rank",
        ),
        pytest.param(
            "k7/4p3/3R1N2/8/8/8/8/7K w - - 0 1",
            [Fork("e7", "black", "pawn", ("d6", "f6"), ("rook", "knight"))],
            id="black-pawn-on-home-rank-forks-6th-rank",
        ),
    ],
)
def test_pawn_on_seventh_or_second_rank_forks_the_squares_ahead(fen, expected):
    """Pawns on the 7th/2nd ranks fork diagonally forward, including onto the back rank."""
    result = find_forks(fen)

    assert result == expected


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("7k/8/8/1n6/P6r/8/8/K7 w - - 0 1", id="white-a-pawn"),
        pytest.param("7k/8/r7/6n1/7P/8/8/1K6 w - - 0 1", id="white-h-pawn"),
        pytest.param("k7/8/8/p7/1N6/7R/8/7K w - - 0 1", id="black-a-pawn"),
        pytest.param("2k5/8/8/R6p/6N1/8/8/7K w - - 0 1", id="black-h-pawn"),
    ],
)
def test_edge_file_pawn_attacks_do_not_wrap_to_the_other_side(fen):
    """An a/h-file pawn attacks one square only; the wrapped square on the far file is not a target."""
    result = find_forks(fen)

    assert result == []


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("4k3/8/3N4/8/8/8/8/4K3 b - - 0 1", id="bare-black-king-checked-by-knight"),
        pytest.param("4k3/8/8/8/8/8/8/q3K3 w - - 0 1", id="bare-white-king-checked-by-queen"),
    ],
)
def test_bare_king_alone_is_one_target_so_no_fork(fen):
    """A side with only its king offers one target, so attacking it alone is never a fork."""
    result = find_forks(fen)

    assert result == []


@pytest.mark.parametrize(
    "fen",
    [
        pytest.param("not a fen", id="garbage"),
        pytest.param("", id="empty"),
        pytest.param("8/8/8/8/8/8/8/8 w - - 0 1", id="no-kings"),
        pytest.param("4k3/8/8/8/8/8/8/8 w - - 0 1", id="bare-black-king-only"),
        pytest.param("4k3/8/8/8/8/8/8/4R1K1 w - - 0 1", id="opposite-side-in-check"),
        pytest.param("P3k3/8/8/8/8/8/8/4K3 w - - 0 1", id="white-pawn-on-8th-rank"),
        pytest.param("4k3/8/8/8/8/8/8/p3K3 w - - 0 1", id="black-pawn-on-1st-rank"),
    ],
)
def test_invalid_fen_raises_exactly_tactics_error(fen):
    """Invalid input raises TacticsError itself, not a subclass or a bare ValueError."""
    with pytest.raises(TacticsError) as exc_info:
        find_forks(fen)

    assert type(exc_info.value) is TacticsError
    assert "invalid FEN" in str(exc_info.value)
