from __future__ import annotations

# Public-facing schemas for the /api/v1/me/* endpoints. Kept separate from ORM
# models so we can compose across tables (attempts, run_results, problems,
# learner_sessions) without coupling the response shape to any single model.
from datetime import datetime

from pydantic import BaseModel


class DifficultyStats(BaseModel):
    attempted: int
    solved: int


class RecentAttempt(BaseModel):
    problem_slug: str
    problem_title: str
    difficulty: str
    status: str
    submitted_at: datetime


class SolvedProblem(BaseModel):
    slug: str
    title: str
    difficulty: str


class StatsResponse(BaseModel):
    total_attempted: int
    total_solved: int
    # Keys are always "easy", "medium", "hard"; zeros filled in for missing buckets.
    by_difficulty: dict[str, DifficultyStats]
    # Up to 5 tags with the lowest solve rate (must have >= 2 attempts each).
    weak_tags: list[str]
    # Last 10 attempts by submitted_at DESC.
    recent_attempts: list[RecentAttempt]
    hint_sessions: int
    # All problems where the user has at least one passing run.
    solved_problems: list[SolvedProblem]


class Suggestion(BaseModel):
    slug: str
    title: str
    difficulty: str
    tags: list[str]
    reason: str


class SuggestResponse(BaseModel):
    suggestions: list[Suggestion]
