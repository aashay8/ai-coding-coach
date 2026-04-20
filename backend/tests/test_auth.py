from __future__ import annotations

# Auth API tests: register, token (login), /auth/me. Exercises the full stack
# against a real Postgres (via testcontainers) so we catch schema / session
# bugs that mocks would hide.
import pytest
from httpx import AsyncClient


@pytest.mark.integration
async def test_register_creates_user(app_client: AsyncClient) -> None:
    resp = await app_client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "password": "sup3r-secret-pw"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "alice@example.com"
    assert body["is_active"] is True
    assert body["is_admin"] is False
    # Password/hash must never leak in the response.
    assert "password" not in body
    assert "password_hash" not in body


@pytest.mark.integration
async def test_register_duplicate_email_conflicts(app_client: AsyncClient) -> None:
    payload = {"email": "bob@example.com", "password": "sup3r-secret-pw"}
    first = await app_client.post("/api/v1/auth/register", json=payload)
    assert first.status_code == 201
    dup = await app_client.post("/api/v1/auth/register", json=payload)
    assert dup.status_code == 409


@pytest.mark.integration
async def test_register_is_case_insensitive_on_email(app_client: AsyncClient) -> None:
    first = await app_client.post(
        "/api/v1/auth/register",
        json={"email": "Carol@Example.com", "password": "sup3r-secret-pw"},
    )
    assert first.status_code == 201
    # Mixed-case duplicate should still conflict because emails are lowercased.
    dup = await app_client.post(
        "/api/v1/auth/register",
        json={"email": "carol@example.com", "password": "sup3r-secret-pw"},
    )
    assert dup.status_code == 409


@pytest.mark.integration
async def test_register_rejects_short_password(app_client: AsyncClient) -> None:
    resp = await app_client.post(
        "/api/v1/auth/register",
        json={"email": "dan@example.com", "password": "short"},
    )
    # Pydantic validation error → 422.
    assert resp.status_code == 422


@pytest.mark.integration
async def test_login_returns_bearer_token(app_client: AsyncClient) -> None:
    await app_client.post(
        "/api/v1/auth/register",
        json={"email": "erin@example.com", "password": "sup3r-secret-pw"},
    )
    resp = await app_client.post(
        "/api/v1/auth/token",
        data={"username": "erin@example.com", "password": "sup3r-secret-pw"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert isinstance(body["access_token"], str) and body["access_token"]


@pytest.mark.integration
async def test_login_rejects_wrong_password(app_client: AsyncClient) -> None:
    await app_client.post(
        "/api/v1/auth/register",
        json={"email": "fay@example.com", "password": "sup3r-secret-pw"},
    )
    resp = await app_client.post(
        "/api/v1/auth/token",
        data={"username": "fay@example.com", "password": "totally-wrong"},
    )
    assert resp.status_code == 401


@pytest.mark.integration
async def test_login_rejects_unknown_email(app_client: AsyncClient) -> None:
    resp = await app_client.post(
        "/api/v1/auth/token",
        data={"username": "ghost@example.com", "password": "sup3r-secret-pw"},
    )
    # Identical 401 to wrong-password — don't leak which accounts exist.
    assert resp.status_code == 401


@pytest.mark.integration
async def test_me_requires_auth(app_client: AsyncClient) -> None:
    resp = await app_client.get("/api/v1/auth/me")
    assert resp.status_code == 401


@pytest.mark.integration
async def test_me_returns_current_user(app_client: AsyncClient) -> None:
    await app_client.post(
        "/api/v1/auth/register",
        json={"email": "gail@example.com", "password": "sup3r-secret-pw"},
    )
    token_resp = await app_client.post(
        "/api/v1/auth/token",
        data={"username": "gail@example.com", "password": "sup3r-secret-pw"},
    )
    token = token_resp.json()["access_token"]

    me = await app_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    body = me.json()
    assert body["email"] == "gail@example.com"
    assert body["is_admin"] is False


@pytest.mark.integration
async def test_me_rejects_garbage_token(app_client: AsyncClient) -> None:
    resp = await app_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-jwt"},
    )
    assert resp.status_code == 401
