#!/usr/bin/env python
"""Seed the database with the canonical starter problem set.

Run via:
    poetry run python scripts/seed_problems.py

Safe to re-run — the seed upserts by slug, so rows are updated in place
rather than duplicated.
"""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

# The app is laid out so imports resolve as `app.*` with `backend/` on the
# path (pytest uses `pythonpath = ["backend"]`, alembic uses
# `prepend_sys_path = backend`). This script is launched from the repo root,
# so wire that up before importing.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import make_engine, make_sessionmaker
from app.services.problem_seed import seed_problems

logger = logging.getLogger("seed")


async def main() -> None:
    settings = get_settings()
    configure_logging(settings)

    engine = make_engine(settings.DATABASE_URL)
    sessionmaker = make_sessionmaker(engine)
    try:
        async with sessionmaker() as session:
            count = await seed_problems(session)
            await session.commit()
        logger.info("seeded %d problems", count)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
