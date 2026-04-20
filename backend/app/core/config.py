from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve .env from the repo root, not CWD — otherwise running uvicorn from
# anywhere except the repo root silently drops the env file and Settings fails
# with "JWT_SECRET missing" even though .env is populated.
_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_ENV_FILE, extra="ignore")

    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # Postgres — the parts are authoritative. docker-compose reads POSTGRES_*
    # from the same .env, so creds aren't duplicated across env vars.
    POSTGRES_DB: str = "codecoach"
    POSTGRES_USER: str = "codecoach"
    POSTGRES_PASSWORD: str = "change-me-locally"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432

    # Redis — same shape as Postgres. REDIS_PASSWORD is optional because the
    # dev compose stack runs Redis without auth.
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str | None = None

    # Composed URLs. Leave blank to have them built from the parts above; set
    # them explicitly (env or kwarg) to override — tests do this to point at
    # testcontainer-provisioned Postgres/Redis whose ports are ephemeral.
    DATABASE_URL: str = ""
    REDIS_URL: str = ""

    # Ollama — local only, no cloud fallback
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5-coder:7b"
    OLLAMA_TIMEOUT_SECONDS: int = 60

    # JWT auth — required; no default so a misconfigured env fails loudly
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # Sandbox Docker exec limits
    SANDBOX_MEMORY_MB: int = 256
    SANDBOX_CPU: float = 1.0
    SANDBOX_PIDS_LIMIT: int = 64
    SANDBOX_WALL_TIMEOUT_SECONDS: int = 10
    SANDBOX_TMPFS_MB: int = 64
    SANDBOX_PYTHON_IMAGE: str = "codecoach-sandbox-python:latest"

    # Frontend (Vite reads VITE_* at build time; documented here for completeness)
    VITE_API_BASE_URL: str = "http://localhost:8000"

    @model_validator(mode="after")
    def _compose_urls(self) -> Self:
        # Only compose when the URL wasn't explicitly provided — preserves the
        # testcontainers override path (tests pass DATABASE_URL/REDIS_URL kwargs
        # with ephemeral ports that the defaults can't know about).
        if not self.DATABASE_URL:
            self.DATABASE_URL = (
                f"postgresql+asyncpg://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
                f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
            )
        if not self.REDIS_URL:
            auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
            self.REDIS_URL = f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
