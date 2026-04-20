from __future__ import annotations

# /sessions — create a learner session against a problem and pull hints off
# the ladder. The ladder state lives in Postgres; generated hints are cached
# in Redis. A session belongs to exactly one user; cross-user access 404s
# (rather than 403) so we don't disclose session IDs belonging to others.
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.models.learner_session import LADDER_START, MAX_LEVEL
from app.db.models.user import User
from app.db.session import get_db
from app.repos.learner_session import LearnerSessionRepo
from app.repos.problem import ProblemRepo
from app.schemas.hint import HintRequest, HintResponse, SessionCreate, SessionRead
from app.services.hint_service import HintService
from app.services.ollama_client import OllamaError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/sessions", tags=["sessions"])


def get_hint_service(request: Request) -> HintService:
    """HintService is created once at startup and pinned to app.state."""
    svc = getattr(request.app.state, "hint_service", None)
    if svc is None:
        # Should never happen — create_app wires this up. Loud failure is
        # better than a None dereference deep in a route handler.
        raise RuntimeError("hint_service missing from app.state; check create_app()")
    if not isinstance(svc, HintService):
        raise TypeError(f"app.state.hint_service is not a HintService: {type(svc)!r}")
    return svc


@router.post("", response_model=SessionRead, status_code=status.HTTP_201_CREATED)
async def create_session(
    payload: SessionCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
) -> SessionRead:
    problem = await ProblemRepo(session).get_by_slug(payload.problem_slug)
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    row = await LearnerSessionRepo(session).create(
        user_id=user.id,
        problem_id=problem.id,
        aggressiveness=payload.aggressiveness,
        start_level=LADDER_START[payload.aggressiveness],
    )
    return SessionRead.model_validate(row)


@router.post("/{session_id}/hint", response_model=HintResponse)
async def get_hint(
    session_id: int,
    payload: HintRequest,
    session: Annotated[AsyncSession, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    hint_service: Annotated[HintService, Depends(get_hint_service)],
) -> HintResponse:
    repo = LearnerSessionRepo(session)
    row = await repo.get_by_id(session_id)
    # 404 (not 403) for cross-user access so session IDs aren't enumerable.
    if row is None or row.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    if payload.advance and row.current_level < MAX_LEVEL:
        row = await repo.set_level(row, row.current_level + 1)

    problem = await ProblemRepo(session).get_by_id(row.problem_id)
    if problem is None:
        # Defensive — FK cascade should have deleted the session first.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")

    try:
        result = await hint_service.get_hint(
            problem=problem,
            code=payload.code,
            aggressiveness=row.aggressiveness,
            level=row.current_level,
        )
    except OllamaError as e:
        # Bubble up as 503 so the frontend can show "hint service unavailable"
        # without treating it as a learner error.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Hint service unavailable: {e}",
        ) from e

    return HintResponse(
        session_id=row.id,
        level=result.level,
        content=result.content,
        cached=result.cached,
    )
