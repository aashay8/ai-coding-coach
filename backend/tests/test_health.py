from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_health_all_up(app_client: AsyncClient) -> None:
    # Ollama is not guaranteed in CI; mock its helper so only DB + Redis are real.
    with patch("app.api.health._ping_ollama", new=AsyncMock(return_value="ok")):
        response = await app_client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["db"] == "ok"
    assert body["redis"] == "ok"
    assert body["ollama"] == "ok"


@pytest.mark.integration
async def test_health_db_down(bad_db_client: AsyncClient) -> None:
    with (
        patch("app.api.health._ping_ollama", new=AsyncMock(return_value="ok")),
        patch("app.api.health._ping_redis", new=AsyncMock(return_value="ok")),
    ):
        response = await bad_db_client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["db"] == "unavailable"
    assert body["status"] == "degraded"


@pytest.mark.integration
async def test_health_ollama_down(bad_ollama_client: AsyncClient) -> None:
    response = await bad_ollama_client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["ollama"] == "unavailable"
    assert body["db"] == "ok"
    assert body["status"] == "degraded"
