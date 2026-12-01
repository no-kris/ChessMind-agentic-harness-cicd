"""Per-move analysis payload (plan Phase 4): canonical positions, centipawn loss, bucket and tactical alerts.

No FastAPI and no LLM here. The engine is reached only through the injected PositionAnalyser,
and the session game store is never touched: the analysis is stateless.
"""

import logging
from dataclasses import dataclass

import chess

from app.services import classify, forks, moves, tactics
from app.services.engine import MATE_SCORE
from app.services.position_analysis import EngineUnavailableError, PositionAnalyser

logger = logging.getLogger(__name__)

# Pin alert names match decision-011 (app.services.coach); redeclared so this Phase 4 module
# does not depend on the Phase 5 coach module.
OWN_PIECE_PINNED = "own_piece_pinned"
OPPONENT_PIECE_PINNED = "opponent_piece_pinned"
OWN_PIECES_FORKED = "own_pieces_forked"
OPPONENT_PIECES_FORKED = "opponent_pieces_forked"


@dataclass(frozen=True)
class MoveAnalysis:
    """Per-move analysis payload (plan Phase 4): positions, move, metrics and tactical alerts."""

    move: str
    san: str
    fen_before: str
    fen_after: str
    delta_cp: int
    bucket: str
    tactical_alerts: tuple[str, ...]


async def _best_score(analyser: PositionAnalyser, fen: str) -> int:
    """Run the analyser on one FEN and return its best line's score, or raise EngineUnavailableError if empty."""
    lines = await analyser(fen)
    if not lines:
        raise EngineUnavailableError(f"engine returned no analysis for FEN {fen!r}; expected at least one line")
    return lines[0]["score_cp"]


async def _result_score(analyser: PositionAnalyser, fen_after: str) -> int:
    """Score the position after the move for the opponent; finished games skip the engine."""
    board_after = chess.Board(fen_after)
    if board_after.is_checkmate():
        return -MATE_SCORE
    if board_after.is_game_over(claim_draw=False):
        return 0
    return await _best_score(analyser, fen_after)


def _tactical_alerts(fen_before: str, fen_after: str) -> tuple[str, ...]:
    """List pin and fork alerts in the position after the move, relative to the mover, in fixed order."""
    mover = chess.COLOR_NAMES[chess.Board(fen_before).turn]
    pinned_colors = {pin.pinned_color for pin in tactics.find_pins(fen_after)}
    forker_colors = {fork.forker_color for fork in forks.find_forks(fen_after)}
    alerts: list[str] = []
    if mover in pinned_colors:
        alerts.append(OWN_PIECE_PINNED)
    if pinned_colors - {mover}:
        alerts.append(OPPONENT_PIECE_PINNED)
    if forker_colors - {mover}:
        alerts.append(OWN_PIECES_FORKED)
    if mover in forker_colors:
        alerts.append(OPPONENT_PIECES_FORKED)
    return tuple(alerts)


async def analyse_move(fen: str, move: str, analyser: PositionAnalyser) -> MoveAnalysis:
    """Apply a UCI move, score it with the analyser, detect pins/forks and bundle the payload.

    MoveError (bad FEN, non-UCI or illegal move) is raised before the analyser is called.
    EngineUnavailableError from the analyser, or for an empty analysis, propagates unchanged.
    """
    result = moves.apply_move(fen, move)
    best_cp = await _best_score(analyser, result.fen_before)
    result_cp = await _result_score(analyser, result.fen_after)
    delta_cp = classify.eval_loss(best_cp, result_cp)
    return MoveAnalysis(
        move=result.move,
        san=result.san,
        fen_before=result.fen_before,
        fen_after=result.fen_after,
        delta_cp=delta_cp,
        bucket=classify.bucket(delta_cp),
        tactical_alerts=_tactical_alerts(result.fen_before, result.fen_after),
    )
