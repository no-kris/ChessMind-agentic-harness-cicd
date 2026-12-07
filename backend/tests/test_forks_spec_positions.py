"""Pre-freeze confirmation of the positions in the fork-detection spec.

Scratch check required by
docs/orchestrator-runs/fork-detection-2026-11-23/spec.md section 5
("FEN verification"). It uses test-side python-chess only and does not import
app.services.forks. For every FEN in spec section 5 it asserts that the
position is valid and that, for every pawn, knight, rook and queen,
board.attacks(square) intersected with the enemy's non-pawn pieces gives
exactly the forks the spec expects (and none in the no-fork cases).
"""

import chess
import pytest

_FORKER_TYPES = (chess.PAWN, chess.KNIGHT, chess.ROOK, chess.QUEEN)
_TARGET_TYPES = (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)


def _geometric_forks(fen):
    """Return (forker, color, piece, target squares, target pieces) tuples for a valid FEN."""
    board = chess.Board(fen)
    assert board.is_valid(), f"{fen!r} is not a valid position: {board.status()!r}"
    forks = []
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is None or piece.piece_type not in _FORKER_TYPES:
            continue
        enemy_targets = chess.SquareSet()
        for target_type in _TARGET_TYPES:
            enemy_targets |= board.pieces(target_type, not piece.color)
        targets = list(board.attacks(square) & enemy_targets)
        if len(targets) >= 2:
            forks.append(
                (
                    chess.square_name(square),
                    chess.COLOR_NAMES[piece.color],
                    chess.PIECE_NAMES[piece.piece_type],
                    tuple(chess.square_name(t) for t in targets),
                    tuple(chess.PIECE_NAMES[board.piece_type_at(t)] for t in targets),
                )
            )
    return forks


@pytest.mark.parametrize(
    ("fen", "expected"),
    [
        pytest.param(
            "k7/2r5/5q2/3N4/8/8/8/7K w - - 0 1",
            [("d5", "white", "knight", ("f6", "c7"), ("queen", "rook"))],
            id="5.1-knight-forks-rook-and-queen",
        ),
        pytest.param(
            "r3k3/2N5/8/8/8/8/8/7K b - - 0 1",
            [("c7", "white", "knight", ("a8", "e8"), ("rook", "king"))],
            id="5.1-knight-royal-fork",
        ),
        pytest.param(
            "k7/2r1q3/5b2/3N4/8/8/8/7K w - - 0 1",
            [("d5", "white", "knight", ("f6", "c7", "e7"), ("bishop", "rook", "queen"))],
            id="5.1-knight-three-targets-verify",
        ),
        pytest.param(
            "7k/8/8/3n1b2/4P3/8/8/K7 w - - 0 1",
            [("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))],
            id="5.1-white-pawn-fork",
        ),
        pytest.param(
            "k7/8/8/3p4/2R1N3/8/8/7K w - - 0 1",
            [("d5", "black", "pawn", ("c4", "e4"), ("rook", "knight"))],
            id="5.1-black-pawn-fork",
        ),
        pytest.param(
            "7k/3n4/8/8/3R2b1/8/8/K7 w - - 0 1",
            [("d4", "white", "rook", ("g4", "d7"), ("bishop", "knight"))],
            id="5.1-rook-fork-file-and-rank",
        ),
        pytest.param(
            "7k/8/8/R3q3/8/8/7K/8 w - - 0 1",
            [("e5", "black", "queen", ("h2", "a5"), ("king", "rook"))],
            id="5.1-queen-fork-rank-and-diagonal",
        ),
        pytest.param(
            "7k/8/8/8/1b6/b7/N2n4/1Nn4K w - - 0 1",
            [
                ("b1", "white", "knight", ("d2", "a3"), ("knight", "bishop")),
                ("a2", "white", "knight", ("c1", "b4"), ("knight", "bishop")),
            ],
            id="5.3-one-color-ordering-verify",
        ),
        pytest.param(
            "7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 w - - 0 1",
            [
                ("d3", "black", "pawn", ("c2", "e2"), ("rook", "bishop")),
                ("e5", "white", "knight", ("g6", "d7"), ("bishop", "rook")),
            ],
            id="5.3-both-sides-ordering-verify",
        ),
        pytest.param(
            "7k/3r4/6b1/4N3/8/3p4/2R1B3/K7 b - - 0 1",
            [
                ("d3", "black", "pawn", ("c2", "e2"), ("rook", "bishop")),
                ("e5", "white", "knight", ("g6", "d7"), ("bishop", "rook")),
            ],
            id="5.3-side-to-move-black",
        ),
        pytest.param(
            "7k/r7/8/8/R2n2b1/8/8/K7 w - - 0 1",
            [("a4", "white", "rook", ("d4", "a7"), ("knight", "rook"))],
            id="5.4-slider-stops-at-first-piece",
        ),
        pytest.param(
            "k3r3/8/3q4/6b1/4N3/8/8/4K3 w - - 0 1",
            [("e4", "white", "knight", ("g5", "d6"), ("bishop", "queen"))],
            id="5.4-pinned-forker",
        ),
        pytest.param(
            "7k/8/4p3/3n1b2/4P3/8/8/K7 w - - 0 1",
            [("e4", "white", "pawn", ("d5", "f5"), ("knight", "bishop"))],
            id="5.4-defended-targets",
        ),
        pytest.param("7k/r5n1/8/8/3B4/8/8/4K3 w - - 0 1", [], id="5.5-bishop-is-not-a-forker"),
        pytest.param("7k/8/8/3n1n2/4K3/8/8/8 w - - 0 1", [], id="5.5-king-is-not-a-forker"),
        pytest.param("7k/8/3p4/8/3R2p1/8/8/K7 w - - 0 1", [], id="5.5-pawns-are-not-targets"),
        pytest.param(
            "7k/8/3p4/8/3R2b1/8/8/K7 w - - 0 1", [], id="5.5-pawn-and-piece-is-one-target"
        ),
        pytest.param("k7/2R5/5Q2/3N4/8/8/8/7K w - - 0 1", [], id="5.5-own-pieces-are-not-targets"),
        pytest.param(
            "7k/8/8/8/4P3/3n1b2/8/K7 w - - 0 1", [], id="5.5-pawn-does-not-attack-backwards"
        ),
        pytest.param(
            "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1",
            [],
            id="5.6-start-position",
        ),
        pytest.param("4k3/8/8/8/8/8/8/4K3 w - - 0 1", [], id="5.6-bare-kings"),
    ],
)
def test_spec_position_is_valid_and_has_the_expected_geometric_forks(fen, expected):
    """Each spec FEN is valid and its attack sets give exactly the spec's expected forks."""
    assert _geometric_forks(fen) == expected


def test_spec_bishop_and_king_in_no_fork_cases_do_attack_two_enemy_pieces():
    """The excluded-forker cases really do have a bishop or king attacking two enemy pieces."""
    bishop_board = chess.Board("7k/r5n1/8/8/3B4/8/8/4K3 w - - 0 1")
    king_board = chess.Board("7k/8/8/3n1n2/4K3/8/8/8 w - - 0 1")

    assert set(bishop_board.attacks(chess.D4)) >= {chess.A7, chess.G7}
    assert set(king_board.attacks(chess.E4)) >= {chess.D5, chess.F5}


def test_spec_slider_case_has_enemy_bishop_behind_the_first_piece():
    """In the 5.4 slider case the g4 bishop sits behind d4 and is not in the rook's attacks."""
    board = chess.Board("7k/r7/8/8/R2n2b1/8/8/K7 w - - 0 1")

    assert board.piece_type_at(chess.G4) == chess.BISHOP
    assert chess.G4 not in board.attacks(chess.A4)


def test_spec_pinned_forker_precondition_holds():
    """The 5.4 pinned-forker precondition holds: the e4 knight is pinned to the e1 king."""
    board = chess.Board("k3r3/8/3q4/6b1/4N3/8/8/4K3 w - - 0 1")

    assert board.is_pinned(chess.WHITE, chess.E4)


def test_spec_defended_targets_precondition_holds():
    """The 5.4 defended-targets precondition holds: black defends both d5 and f5."""
    board = chess.Board("7k/8/4p3/3n1b2/4P3/8/8/K7 w - - 0 1")

    assert board.is_attacked_by(chess.BLACK, chess.D5)
    assert board.is_attacked_by(chess.BLACK, chess.F5)


@pytest.mark.parametrize("fen", ["not a fen", ""], ids=["garbage", "empty"])
def test_spec_unparseable_fen_raises_value_error_in_python_chess(fen):
    """The 5.8 parse-failure inputs make chess.Board raise ValueError."""
    with pytest.raises(ValueError):
        chess.Board(fen)


@pytest.mark.parametrize(
    "fen",
    ["8/8/8/8/8/8/8/8 w - - 0 1", "4k3/8/8/8/8/8/8/4R1K1 w - - 0 1"],
    ids=["no-kings", "opposite-side-in-check"],
)
def test_spec_illegal_position_parses_but_is_not_valid(fen):
    """The 5.8 illegal-position inputs parse but fail board.is_valid()."""
    board = chess.Board(fen)

    assert not board.is_valid()
