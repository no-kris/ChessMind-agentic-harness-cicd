"""File control: report open and semi-open files and the file status of every rook and queen."""

import logging
from dataclasses import dataclass

import chess

from app.services.tactics import TacticsError

logger = logging.getLogger(__name__)

_COLORS_WHITE_FIRST = (chess.WHITE, chess.BLACK)
_MAJOR_PIECE_TYPES = frozenset((chess.ROOK, chess.QUEEN))
_OPEN = "open"
_SEMI_OPEN = "semi_open"
_CLOSED = "closed"
_CONTESTED = "contested"


@dataclass(frozen=True)
class OpenFile:
    """One open or semi-open file and which side's rooks/queens control it."""

    file: str
    file_status: str
    open_for: tuple[str, ...]
    controlled_by: str | None


@dataclass(frozen=True)
class MajorPiecePosition:
    """One rook or queen and the status of its file from its own side's point of view."""

    square: str
    color: str
    piece: str
    file_status: str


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


def _has_pawn_on_file(board: chess.Board, color: chess.Color, file_index: int) -> bool:
    """Tell whether a color has at least one pawn anywhere on the given file."""
    return bool(board.pieces_mask(chess.PAWN, color) & chess.BB_FILES[file_index])


def _has_major_piece_on_file(board: chess.Board, color: chess.Color, file_index: int) -> bool:
    """Tell whether a color has at least one rook or queen anywhere on the given file."""
    majors = board.pieces_mask(chess.ROOK, color) | board.pieces_mask(chess.QUEEN, color)
    return bool(majors & chess.BB_FILES[file_index])


def _file_status_for(board: chess.Board, color: chess.Color, file_index: int) -> str:
    """Classify a file from one color's point of view as open, semi_open or closed by pawn presence."""
    if _has_pawn_on_file(board, color, file_index):
        return _CLOSED
    if _has_pawn_on_file(board, not color, file_index):
        return _SEMI_OPEN
    return _OPEN


def _open_file_at(board: chess.Board, file_index: int) -> OpenFile | None:
    """Build the OpenFile for one file, or None if both colors have a pawn on it (closed)."""
    eligible = tuple(
        color for color in _COLORS_WHITE_FIRST if not _has_pawn_on_file(board, color, file_index)
    )
    if not eligible:
        return None
    controllers = [color for color in eligible if _has_major_piece_on_file(board, color, file_index)]
    controlled_by: str | None
    if not controllers:
        controlled_by = None
    elif len(controllers) == 1:
        controlled_by = chess.COLOR_NAMES[controllers[0]]
    else:
        controlled_by = _CONTESTED
    return OpenFile(
        file=chess.FILE_NAMES[file_index],
        file_status=_OPEN if len(eligible) == 2 else _SEMI_OPEN,
        open_for=tuple(chess.COLOR_NAMES[color] for color in eligible),
        controlled_by=controlled_by,
    )


def find_open_files(fen: str) -> list[OpenFile]:
    """Return every open or semi-open file in the position, ordered from the a-file to the h-file."""
    board = _parse_board(fen)
    open_files: list[OpenFile] = []
    for file_index in range(len(chess.FILE_NAMES)):
        open_file = _open_file_at(board, file_index)
        if open_file is not None:
            open_files.append(open_file)
    logger.debug("found %d open or semi-open files in %s", len(open_files), board.fen())
    return open_files


def find_major_piece_positions(fen: str) -> list[MajorPiecePosition]:
    """Return every rook and queen of both colors with its file status, ordered by square index."""
    board = _parse_board(fen)
    positions: list[MajorPiecePosition] = []
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is None or piece.piece_type not in _MAJOR_PIECE_TYPES:
            continue
        positions.append(
            MajorPiecePosition(
                square=chess.square_name(square),
                color=chess.COLOR_NAMES[piece.color],
                piece=chess.PIECE_NAMES[piece.piece_type],
                file_status=_file_status_for(board, piece.color, chess.square_file(square)),
            )
        )
    logger.debug("found %d rooks and queens in %s", len(positions), board.fen())
    return positions
