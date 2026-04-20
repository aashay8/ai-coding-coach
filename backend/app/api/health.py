from __future__ import annotations

# /health — fan-out reachability probe for the three things we can't run
# without: Postgres, Redis, Ollama. Stays at the URL root (not /api/v1/)
# because probes shouldn't care about the API version. Always returns 200
# so an uptime monitor can alert on individual fields rather than the
# endpoint being down.
import asyncio
import logging
from collections.abc import Awaitable
from typing import cast

import httpx
import redis.asyncio as aioredis
from fastapi import APIRouter, Request
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings

logger = logging.getLogger(__name__)
router = APIRouter(tags=["ops"])


class HealthResponse(BaseModel):
    status: str
    db: str
    redis: str
    ollama: str


async def _ping_db(database_url: str) -> str:
    engine = create_async_engine(database_url, poolclass=NullPool)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:
        logger.debug("DB ping failed", exc_info=True)
        return "unavailable"
    else:
        return "ok"
    finally:
        await engine.dispose()


async def _ping_redis(redis_url: str) -> str:
    # from_url is typed as no-untyped-call in some redis releases; pair with
    # unused-ignore so warn_unused_ignores doesn't bark when the stubs change.
    client = aioredis.from_url(redis_url, socket_connect_timeout=2)  # type: ignore[no-untyped-call, unused-ignore]
    try:
        # redis.asyncio's ping() is typed as Awaitable[bool] | bool in the
        # stubs (because the class is shared with the sync client); cast
        # resolves the union for the async client we actually have here.
        await cast(Awaitable[bool], client.ping())
    except Exception:
        logger.debug("Redis ping failed", exc_info=True)
        return "unavailable"
    else:
        return "ok"
    finally:
        await client.aclose()


async def _ping_ollama(base_url: str) -> str:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{base_url}/api/tags")
            resp.raise_for_status()
    except Exception:
        logger.debug("Ollama ping failed", exc_info=True)
        return "unavailable"
    else:
        return "ok"


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    """
    Returns the reachability status of Postgres, Redis, and Ollama.
    Always responds 200; individual fields show "unavailable" on failure.
    """
    settings: Settings = request.app.state.settings
    db, redis_status, ollama = await asyncio.gather(
        _ping_db(settings.DATABASE_URL),
        _ping_redis(settings.REDIS_URL),
        _ping_ollama(settings.OLLAMA_BASE_URL),
    )
    overall = "ok" if db == "ok" and redis_status == "ok" and ollama == "ok" else "degraded"
    return HealthResponse(status=overall, db=db, redis=redis_status, ollama=ollama)
