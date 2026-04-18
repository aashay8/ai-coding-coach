from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # Database — required; no default so a misconfigured env fails loudly
    DATABASE_URL: str

    # Individual Postgres vars used by docker-compose (not by the app directly)
    POSTGRES_DB: str = "codecoach"
    POSTGRES_USER: str = "codecoach"
    POSTGRES_PASSWORD: str = "change-me-locally"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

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


@lru_cache
def get_settings() -> Settings:
    return Settings()
