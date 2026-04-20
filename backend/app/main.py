from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.auth import router as auth_router
from app.api.health import router as health_router
from app.api.problems import router as problems_router
from app.api.runs import router as runs_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.session import make_engine, make_sessionmaker


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()

    # Build the engine + sessionmaker up front so they're available even when
    # the lifespan hasn't run yet (e.g. httpx ASGITransport in tests skips it).
    # The lifespan still runs in prod to call `configure_logging` and dispose
    # the engine cleanly on shutdown.
    eager_engine = make_engine(cfg.DATABASE_URL)
    eager_sessionmaker = make_sessionmaker(eager_engine)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        configure_logging(cfg)
        yield
        await eager_engine.dispose()

    app = FastAPI(
        title="CodeCoach",
        description="Privacy-first, local-only interview coding tutor.",
        lifespan=lifespan,
    )

    # Attach everything the request-scope dependencies read off app.state.
    app.state.settings = cfg
    app.state.engine = eager_engine
    app.state.sessionmaker = eager_sessionmaker

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://localhost:3000"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(auth_router)
    app.include_router(problems_router)
    app.include_router(runs_router)

    return app


# Module-level instance for uvicorn: `uvicorn app.main:app`
app = create_app()
