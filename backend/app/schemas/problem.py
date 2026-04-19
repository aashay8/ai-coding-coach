from __future__ import annotations

# Public-facing Problem schemas. Hidden fields (test_cases) live on the ORM
# model but are NEVER exposed here — only the sandbox runner may read them.
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.models.problem import Difficulty


class ProblemSummary(BaseModel):
    """Lightweight shape used for problem list endpoints."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    title: str
    difficulty: Difficulty
    tags: list[str]


class ProblemRead(ProblemSummary):
    """Full problem shape — includes description + starter code but NOT test_cases."""

    description: str
    starter_code: dict[str, str]
    created_at: datetime


class ProblemCreate(BaseModel):
    """Admin-only payload used by POST /problems and the seed script."""

    slug: str = Field(min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]*$")
    title: str = Field(min_length=1, max_length=200)
    difficulty: Difficulty
    description: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    starter_code: dict[str, str] = Field(default_factory=dict)
    # Kept loose for now; M4 (sandbox runner) will nail down the concrete shape.
    test_cases: list[dict[str, object]] = Field(default_factory=list)
