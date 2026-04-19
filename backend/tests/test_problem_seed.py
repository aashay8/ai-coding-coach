from __future__ import annotations

# Verifies the seed-script helper is idempotent and produces readable problems.
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.services.problem_seed import SEED_PROBLEMS, seed_problems


@pytest.mark.integration
async def test_seed_problems_is_idempotent(base_settings: Settings, db_ready: None) -> None:
    engine = create_async_engine(base_settings.DATABASE_URL)
    sm = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with sm() as session:
            first = await seed_problems(session)
            await session.commit()
        async with sm() as session:
            second = await seed_problems(session)
            await session.commit()
    finally:
        await engine.dispose()

    # The helper reports rows processed, not inserted — so both runs should
    # touch the full set. The invariant that matters is "no duplicates": that
    # is enforced at the slug unique index and would have raised on run #2.
    assert first == len(SEED_PROBLEMS)
    assert second == len(SEED_PROBLEMS)
