"""Skewer detection: find sliders that attack a valuable enemy piece with a less valuable one behind it."""

import logging
from dataclasses import dataclass
from types import MappingProxyType

import chess

from app.services.tactics import TacticsError

logger = logging.getLogger(__name__)

_SKEWERER_TYPES = frozenset((chess.BISHOP, chess.ROOK, chess.QUEEN))
_PIECE_VALUES = MappingProxyType(
    {
        chess.PAWN: 1,
        chess.KNIGHT: 3,
        chess.BISHOP: 3,
        chess.ROOK: 5,
        chess.QUEEN: 9,
        chess.KING: 100,
    }
)
_REAR_TYPES = frozenset((chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN))


@dataclass(frozen=True)
class Skewer:
    """One skewer: an enemy slider attacking a valuable piece with a less valuable piece behind it."""

    skewerer_square: str
    skewerer_color: str
    skewerer_piece: str
    front_square: str
    front_piece: str
    rear_square: str
    rear_piece: str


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


def _sign(value: int) -> int:
    """Return -1, 0 or 1 according to the sign of an integer."""
    return (value > 0) - (value < 0)


def _first_occupied_beyond(board: chess.Board, origin: chess.Square, front: chess.Square) -> chess.Square | None:
    """Walk from the front square away from the origin and return the first occupied square, if any."""
    file_step = _sign(chess.square_file(front) - chess.square_file(origin))
    rank_step = _sign(chess.square_rank(front) - chess.square_rank(origin))
    file = chess.square_file(front) + file_step
    rank = chess.square_rank(front) + rank_step
    while 0 <= file <= 7 and 0 <= rank <= 7:
        square = chess.square(file, rank)
        if board.piece_at(square) is not None:
            return square
        file += file_step
        rank += rank_step
    return None


def _skewers_from(board: chess.Board, square: chess.Square) -> list[Skewer]:
    """Return the skewers made by the piece on a square, ordered by front square index."""
    piece = board.piece_at(square)
    if piece is None or piece.piece_type not in _SKEWERER_TYPES:
        return []
    enemy = not piece.color
    skewers: list[Skewer] = []
    for front in board.attacks(square) & board.occupied_co[enemy]:
        rear = _first_occupied_beyond(board, square, front)
        if rear is None:
            continue
        rear_piece = board.piece_at(rear)
        front_type = board.piece_type_at(front)
        if rear_piece is None or rear_piece.color != enemy or rear_piece.piece_type not in _REAR_TYPES:
            continue
        if _PIECE_VALUES[front_type] <= _PIECE_VALUES[rear_piece.piece_type]:
            continue
        skewers.append(
            Skewer(
                skewerer_square=chess.square_name(square),
                skewerer_color=chess.COLOR_NAMES[piece.color],
                skewerer_piece=chess.PIECE_NAMES[piece.piece_type],
                front_square=chess.square_name(front),
                front_piece=chess.PIECE_NAMES[front_type],
                rear_square=chess.square_name(rear),
                rear_piece=chess.PIECE_NAMES[rear_piece.piece_type],
            )
        )
    return skewers


def find_skewers(fen: str) -> list[Skewer]:
    """Return every skewer for both colors in the position, ordered by skewerer square then front square."""
    board = _parse_board(fen)
    skewers: list[Skewer] = []
    for square in chess.SQUARES:
        skewers.extend(_skewers_from(board, square))
    logger.debug("found %d skewers in %s", len(skewers), board.fen())
    return skewers
