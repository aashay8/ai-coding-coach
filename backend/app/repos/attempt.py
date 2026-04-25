from __future__ import annotations

# Thin repositories for Attempt and RunResult. Each class owns exactly one
# table; orchestration (create attempt then result, commit) belongs in the
# caller (the run endpoint), not here.
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.attempt import Attempt, RunResult
from app.schemas.run import RunResponse


class AttemptRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        user_id: int,
        problem_id: int,
        code: str,
        language: str,
    ) -> Attempt:
        row = Attempt(
            user_id=user_id,
            problem_id=problem_id,
            code=code,
            language=language,
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row


class RunResultRepo:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create(
        self,
        *,
        attempt_id: int,
        run_response: RunResponse,
    ) -> RunResult:
        passed_count = len([r for r in run_response.results if r.passed])
        failed_count = len(run_response.results) - passed_count

        row = RunResult(
            attempt_id=attempt_id,
            status=run_response.status.value,
            passed_count=passed_count,
            failed_count=failed_count,
            total_duration_ms=run_response.total_duration_ms,
            per_test_json=[r.model_dump() for r in run_response.results],
        )
        self.session.add(row)
        await self.session.flush()
        await self.session.refresh(row)
        return row
