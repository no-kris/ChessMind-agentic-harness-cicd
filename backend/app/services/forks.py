"""Fork detection: find pieces that attack two or more enemy non-pawn pieces at once."""

import logging
from dataclasses import dataclass

import chess

from app.services.tactics import TacticsError

logger = logging.getLogger(__name__)

_FORKER_TYPES = frozenset((chess.PAWN, chess.KNIGHT, chess.ROOK, chess.QUEEN))
_TARGET_TYPES = (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)


@dataclass(frozen=True)
class Fork:
    """One fork: a single piece attacking two or more enemy non-pawn pieces at once."""

    forker_square: str
    forker_color: str
    forker_piece: str
    target_squares: tuple[str, ...]
    target_pieces: tuple[str, ...]


def _status_names(board: chess.Board) -> str:
    """List the python-chess status flags that make a position invalid, e.g. 'NO_WHITE_KING, EMPTY'."""
    status = board.status()
    return ", ".join(flag.name for flag in chess.Status if flag and flag in status)


def _parse_board(fen: str) -> chess.Board:
    """Parse a FEN into a valid board, raising TacticsError so callers never see a bare ValueError."""
    try:
        board = chess.Board(fen)
    except ValueError as exc:
        raise TacticsError(
            f"invalid FEN {fen!r} ({exc}); expected a valid FEN string"
        ) from exc
    if not board.is_valid():
        raise TacticsError(
            f"invalid FEN {fen!r} (illegal position: {_status_names(board)}); "
            "expected a reachable chess position"
        )
    return board


def _target_squares_of(board: chess.Board, color: chess.Color) -> chess.SquareSet:
    """Return the squares of every non-pawn piece of one color, the pieces that can be fork targets."""
    targets = chess.SquareSet()
    for piece_type in _TARGET_TYPES:
        targets |= board.pieces(piece_type, color)
    return targets


def _fork_from(board: chess.Board, square: chess.Square) -> Fork | None:
    """Build the Fork for the piece on a square if it is a forker attacking two or more targets."""
    piece = board.piece_at(square)
    if piece is None or piece.piece_type not in _FORKER_TYPES:
        return None
    targets = board.attacks(square) & _target_squares_of(board, not piece.color)
    if len(targets) < 2:
        return None
    return Fork(
        forker_square=chess.square_name(square),
        forker_color=chess.COLOR_NAMES[piece.color],
        forker_piece=chess.PIECE_NAMES[piece.piece_type],
        target_squares=tuple(chess.square_name(target) for target in targets),
        target_pieces=tuple(chess.PIECE_NAMES[board.piece_type_at(target)] for target in targets),
    )


def find_forks(fen: str) -> list[Fork]:
    """Return every fork for both colors in the position, ordered by forker square."""
    board = _parse_board(fen)
    forks: list[Fork] = []
    for square in chess.SQUARES:
        fork = _fork_from(board, square)
        if fork is not None:
            forks.append(fork)
    logger.debug("found %d forks in %s", len(forks), board.fen())
    return forks
