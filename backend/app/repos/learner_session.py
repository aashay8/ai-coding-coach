from __future__ import annotations

# Thin repository for LearnerSession rows. Kept narrow on purpose — the API
# layer composes create / get_by_id / set_level into richer flows rather
# than this repo growing "orchestration" methods.
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.learner_session import Aggressiveness, LearnerSession


class LearnerSessionRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, session_id: int) -> LearnerSession | None:
        return await self.session.get(LearnerSession, session_id)

    async def create(
        self,
        *,
        user_id: int,
        problem_id: int,
        aggressiveness: Aggressiveness,
        start_level: int,
    ) -> LearnerSession:
        row = LearnerSession(
            user_id=user_id,
            problem_id=problem_id,
            aggressiveness=aggressiveness,
            current_level=start_level,
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def set_level(self, row: LearnerSession, level: int) -> LearnerSession:
        row.current_level = level
        await self.session.flush()
        await self.session.refresh(row)
        return row
