from __future__ import annotations

# Repository pattern for Problem. All reads filter out `test_cases` at the
# schema layer, not here; this repo just returns ORM rows.
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.problem import Difficulty, Problem


class ProblemRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, problem_id: int) -> Problem | None:
        return await self.session.get(Problem, problem_id)

    async def get_by_slug(self, slug: str) -> Problem | None:
        stmt = select(Problem).where(Problem.slug == slug)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_(
        self,
        *,
        difficulty: Difficulty | None = None,
        tag: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[Problem]:
        """List problems with optional difficulty / tag filters."""
        stmt = select(Problem).order_by(Problem.id)
        if difficulty is not None:
            stmt = stmt.where(Problem.difficulty == difficulty)
        if tag is not None:
            # JSONB containment: `tags @> '["graph"]'`. Works regardless of tag order.
            stmt = stmt.where(Problem.tags.contains([tag]))
        stmt = stmt.limit(limit).offset(offset)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def create(
        self,
        *,
        slug: str,
        title: str,
        difficulty: Difficulty,
        description: str,
        tags: list[str],
        starter_code: dict[str, str],
        test_cases: list[dict[str, object]],
    ) -> Problem:
        problem = Problem(
            slug=slug,
            title=title,
            difficulty=difficulty,
            description=description,
            tags=tags,
            starter_code=starter_code,
            test_cases=test_cases,
        )
        self.session.add(problem)
        await self.session.flush()
        await self.session.refresh(problem)
        return problem

    async def upsert_by_slug(
        self,
        *,
        slug: str,
        title: str,
        difficulty: Difficulty,
        description: str,
        tags: list[str],
        starter_code: dict[str, str],
        test_cases: list[dict[str, object]],
    ) -> Problem:
        """Seed-script helper: update in place if slug exists, else create."""
        existing = await self.get_by_slug(slug)
        if existing is None:
            return await self.create(
                slug=slug,
                title=title,
                difficulty=difficulty,
                description=description,
                tags=tags,
                starter_code=starter_code,
                test_cases=test_cases,
            )
        existing.title = title
        existing.difficulty = difficulty
        existing.description = description
        existing.tags = tags
        existing.starter_code = starter_code
        existing.test_cases = test_cases
        await self.session.flush()
        await self.session.refresh(existing)
        return existing
