"""Analysis endpoints: the stateless per-move analysis payload (plan Phase 4), with no LLM call."""

import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.services.move_analysis import analyse_move
from app.services.moves import MoveError
from app.services.position_analysis import EngineUnavailableError, PositionAnalyser, get_position_analyser

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/analysis", tags=["analysis"])

AnalyserDep = Annotated[PositionAnalyser, Depends(get_position_analyser)]

_OPERATION = "analyse move"


class AnalyseMoveRequest(BaseModel):
    """Body of a per-move analysis request: the position and the UCI move played from it."""

    fen: str
    move: str


class MoveAnalysisOut(BaseModel):
    """Per-move analysis payload returned to the UI."""

    move: str
    san: str
    fen_before: str
    fen_after: str
    delta_cp: int
    bucket: str
    tactical_alerts: list[str]


def _error(status_code: int, exc: Exception) -> HTTPException:
    """Build an HTTP error whose string detail names the operation and the service's message."""
    return HTTPException(status_code=status_code, detail=f"{_OPERATION} failed: {exc.args[0]}")


@router.post("/move")
async def analyse_move_route(body: AnalyseMoveRequest, analyser: AnalyserDep) -> MoveAnalysisOut:
    """Analyse one move from a position and return the per-move payload (status 200; nothing is stored).

    Checks run in order: bad FEN or move (400), engine unavailable or empty analysis (503),
    so the engine is never started for input that cannot be applied.
    """
    try:
        analysis = await analyse_move(body.fen, body.move, analyser)
    except MoveError as exc:
        logger.info("rejected move analysis (bad input)")
        raise _error(status.HTTP_400_BAD_REQUEST, exc) from exc
    except EngineUnavailableError as exc:
        logger.info("could not analyse move (engine unavailable)")
        raise _error(status.HTTP_503_SERVICE_UNAVAILABLE, exc) from exc
    logger.info(
        "analysed move %s (bucket %s, %d alerts)",
        analysis.move,
        analysis.bucket,
        len(analysis.tactical_alerts),
    )
    return MoveAnalysisOut(
        move=analysis.move,
        san=analysis.san,
        fen_before=analysis.fen_before,
        fen_after=analysis.fen_after,
        delta_cp=analysis.delta_cp,
        bucket=analysis.bucket,
        tactical_alerts=list(analysis.tactical_alerts),
    )
