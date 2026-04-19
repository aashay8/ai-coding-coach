from __future__ import annotations

# Shared pytest fixtures for backend tests.
#
# A module-scoped PostgresContainer + RedisContainer are spun up once per test
# module, tables are created via `Base.metadata.create_all` (not Alembic —
# faster and Alembic is exercised separately), and three AsyncClient variants
# are provided so health-endpoint tests can simulate partial outages.
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool
from testcontainers.postgres import PostgresContainer
from testcontainers.redis import RedisContainer

from app.core.config import Settings
from app.db import models  # noqa: F401  -- register ORM models on Base.metadata
from app.db.base import Base
from app.main import create_app


@pytest.fixture(scope="module")
def postgres_container() -> PostgresContainer:
    with PostgresContainer("postgres:16", driver="asyncpg") as pg:
        yield pg  # type: ignore[misc]


@pytest.fixture(scope="module")
def redis_container() -> RedisContainer:
    with RedisContainer() as r:
        yield r  # type: ignore[misc]


@pytest.fixture(scope="module")
def base_settings(
    postgres_container: PostgresContainer,
    redis_container: RedisContainer,
) -> Settings:
    redis_host = redis_container.get_container_host_ip()
    redis_port = redis_container.get_exposed_port(6379)
    return Settings(
        DATABASE_URL=postgres_container.get_connection_url(),
        REDIS_URL=f"redis://{redis_host}:{redis_port}/0",
        JWT_SECRET="test-secret-not-for-production-use-at-all",
    )


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def db_ready(base_settings: Settings) -> None:
    """Create all tables on the container DB once per module."""
    engine = create_async_engine(base_settings.DATABASE_URL)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    finally:
        await engine.dispose()


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def app_client(base_settings: Settings, db_ready: None) -> AsyncClient:
    # create_app eagerly builds an async engine. For tests, swap it for a
    # NullPool engine so each request opens a fresh asyncpg connection —
    # connection pooling across pytest's function-scoped event loops causes
    # "Event loop is closed" crashes when a pooled connection is reused on a
    # different loop. Also dispose the engine on teardown since httpx's
    # ASGITransport doesn't trigger lifespan shutdown.
    app = create_app(settings=base_settings)
    await app.state.engine.dispose()
    test_engine = create_async_engine(base_settings.DATABASE_URL, poolclass=NullPool)
    app.state.engine = test_engine
    app.state.sessionmaker = async_sessionmaker(test_engine, expire_on_commit=False)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client  # type: ignore[misc]
    finally:
        await test_engine.dispose()


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def bad_db_client(base_settings: Settings) -> AsyncClient:
    """App whose DATABASE_URL points at a closed port — DB ping must fail."""
    bad = base_settings.model_copy(
        update={"DATABASE_URL": "postgresql+asyncpg://x:x@127.0.0.1:1/x"}
    )
    app = create_app(settings=bad)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client  # type: ignore[misc]
    finally:
        await app.state.engine.dispose()


@pytest_asyncio.fixture(scope="module", loop_scope="module")
async def bad_ollama_client(base_settings: Settings) -> AsyncClient:
    """App whose OLLAMA_BASE_URL points at a closed port — Ollama ping must fail."""
    bad = base_settings.model_copy(update={"OLLAMA_BASE_URL": "http://127.0.0.1:19999"})
    app = create_app(settings=bad)
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            yield client  # type: ignore[misc]
    finally:
        await app.state.engine.dispose()
