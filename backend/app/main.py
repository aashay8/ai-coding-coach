from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.me import router as me_router
from app.api.problems import router as problems_router
from app.api.runs import router as runs_router
from app.api.sessions import router as sessions_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.session import make_engine, make_sessionmaker
from app.services.hint_service import HintService
from app.services.ollama_client import OllamaClient


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    # Build the engine + sessionmaker up front so they're available even when
    # the lifespan hasn't run yet (e.g. httpx ASGITransport in tests skips it).
    # The lifespan still runs in prod to call `configure_logging` and dispose
    # the engine cleanly on shutdown.
    eager_engine = make_engine(cfg.DATABASE_URL)
    eager_sessionmaker = make_sessionmaker(eager_engine)

    # Ollama + Redis clients are also built eagerly so the hint service is
    # ready the moment the app starts serving. Redis uses from_url which is
    # lazy on connect (no I/O here); the first real call establishes the
    # socket and raises on failure — which is what we want.
    ollama_client = OllamaClient(
        base_url=cfg.OLLAMA_BASE_URL,
        model=cfg.OLLAMA_MODEL,
        timeout_seconds=cfg.OLLAMA_TIMEOUT_SECONDS,
    )
    redis_client = aioredis.from_url(cfg.REDIS_URL)
    hint_service = HintService(ollama_client, redis_client)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        configure_logging(cfg)
        yield
        await eager_engine.dispose()
        await redis_client.aclose()

    app = FastAPI(
        title="CodeCoach",
        description="Privacy-first, local-only interview coding tutor.",
        lifespan=lifespan,
    )

    # Attach everything the request-scope dependencies read off app.state.
    app.state.settings = cfg
    app.state.engine = eager_engine
    app.state.sessionmaker = eager_sessionmaker
    app.state.hint_service = hint_service
    app.state.redis = redis_client
    app.state.ollama = ollama_client

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Health stays at the root — ops convention, keeps probes independent of
    # the API surface. All learner-facing endpoints mount under /api/v1/* so
    # (a) they can't collide with SPA routes like /problems/:slug served by
    # the frontend, and (b) a future v2 can coexist during migration rather
    # than breaking every client on rollout day.
    app.include_router(health_router)
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(me_router, prefix="/api/v1")
    app.include_router(problems_router, prefix="/api/v1")
    app.include_router(runs_router, prefix="/api/v1")
    app.include_router(sessions_router, prefix="/api/v1")

    return app


# Module-level instance for uvicorn: `uvicorn app.main:app`
app = create_app()
