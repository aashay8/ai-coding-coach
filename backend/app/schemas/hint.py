from __future__ import annotations

# Pydantic shapes for the /api/v1/sessions router. Kept separate from the
# LearnerSession ORM model so (a) we can hide fields like user_id from
# public responses and (b) the frontend's TS types mirror these, not the
# DB columns.
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.models.learner_session import Aggressiveness


class SessionCreate(BaseModel):
    """Request to start a new learner session against a given problem."""

    problem_slug: str
    aggressiveness: Aggressiveness = Aggressiveness.balanced


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    problem_id: int
    aggressiveness: Aggressiveness
    current_level: int
    created_at: datetime
    updated_at: datetime


class HintRequest(BaseModel):
    """Ask for a hint. `advance=true` bumps the ladder before generating."""

    # The learner's current code. Normalized for cache keys; see hint_service.
    code: str = Field(min_length=0, max_length=20_000)
    advance: bool = False


class HintResponse(BaseModel):
    session_id: int
    level: int
    content: str
    cached: bool
