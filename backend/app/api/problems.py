from __future__ import annotations

# Problems router: list + detail for learners, create for admins. Hidden
# test cases are never returned by these endpoints — the response_model
# filters them out even if they somehow made it onto the ORM object.
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin, get_current_user
from app.db.models.problem import Difficulty, Problem
from app.db.models.user import User
from app.db.session import get_db
from app.repos.problem import ProblemRepo
from app.schemas.problem import ProblemCreate, ProblemRead, ProblemSummary

router = APIRouter(prefix="/problems", tags=["problems"])


@router.get("", response_model=list[ProblemSummary])
async def list_problems(
    session: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
    difficulty: Difficulty | None = None,
    tag: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Problem]:
    """Paginated list of problems, optionally filtered by difficulty / tag."""
    return await ProblemRepo(session).list_(
        difficulty=difficulty,
        tag=tag,
        limit=limit,
        offset=offset,
    )


@router.get("/{slug}", response_model=ProblemRead)
async def get_problem(
    slug: str,
    session: Annotated[AsyncSession, Depends(get_db)],
    _user: Annotated[User, Depends(get_current_user)],
) -> Problem:
    """Fetch a single problem by its URL slug."""
    problem = await ProblemRepo(session).get_by_slug(slug)
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found")
    return problem


@router.post(
    "",
    response_model=ProblemRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_problem(
    payload: ProblemCreate,
    session: Annotated[AsyncSession, Depends(get_db)],
    _admin: Annotated[User, Depends(get_current_admin)],
) -> Problem:
    """Admin-only: create a new problem. Used by the seed script and future
    admin UI; the learner-facing frontend never calls this."""
    repo = ProblemRepo(session)
    try:
        return await repo.create(
            slug=payload.slug,
            title=payload.title,
            difficulty=payload.difficulty,
            description=payload.description,
            tags=payload.tags,
            starter_code=payload.starter_code,
            test_cases=payload.test_cases,
        )
    except IntegrityError as e:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Problem with this slug already exists",
        ) from e
