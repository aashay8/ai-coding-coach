from __future__ import annotations

# Problem CRUD tests. Uses a helper to register + token + flip is_admin
# directly in the DB (no admin-promotion endpoint yet — the seed script will
# normally handle this). Verifies the key invariant that `test_cases` is
# NEVER leaked in public responses.
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import Settings
from app.db.models.user import User


async def _promote_to_admin(settings: Settings, email: str) -> None:
    """Flip is_admin=true directly in the DB for the given user."""
    engine = create_async_engine(settings.DATABASE_URL)
    try:
        async with engine.begin() as conn:
            await conn.execute(
                update(User).where(User.email == email.lower()).values(is_admin=True)
            )
    finally:
        await engine.dispose()


async def _register_and_login(
    client: AsyncClient,
    email: str,
    password: str = "sup3r-secret-pw",  # noqa: S107
) -> str:
    reg = await client.post("/api/v1/auth/register", json={"email": email, "password": password})
    assert reg.status_code in (201, 409)
    tok = await client.post(
        "/api/v1/auth/token",
        data={"username": email, "password": password},
    )
    assert tok.status_code == 200, tok.text
    token: str = tok.json()["access_token"]
    return token


def _problem_payload(slug: str = "sample-problem") -> dict[str, Any]:
    return {
        "slug": slug,
        "title": "Sample Problem",
        "difficulty": "easy",
        "description": "A sample problem used by the tests.",
        "tags": ["array", "test"],
        "starter_code": {"python": "def solve():\n    ...\n"},
        "test_cases": [{"input": {"x": 1}, "expected": 2}],
    }


@pytest.mark.integration
async def test_list_problems_requires_auth(app_client: AsyncClient) -> None:
    resp = await app_client.get("/api/v1/problems")
    assert resp.status_code == 401


@pytest.mark.integration
async def test_non_admin_cannot_create_problem(app_client: AsyncClient) -> None:
    token = await _register_and_login(app_client, "learner1@example.com")
    resp = await app_client.post(
        "/api/v1/problems",
        json=_problem_payload("learner-cannot-create"),
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 403


@pytest.mark.integration
async def test_admin_can_create_and_learner_can_read(
    app_client: AsyncClient,
    base_settings: Settings,
) -> None:
    admin_email = "admin1@example.com"
    await _register_and_login(app_client, admin_email)
    await _promote_to_admin(base_settings, admin_email)
    admin_token = await _register_and_login(app_client, admin_email)

    # Admin creates a problem.
    slug = "admin-created-problem"
    create_resp = await app_client.post(
        "/api/v1/problems",
        json=_problem_payload(slug),
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    body = create_resp.json()
    assert body["slug"] == slug
    # Hidden column must not leak, even to admin, via the public ProblemRead shape.
    assert "test_cases" not in body

    # A plain learner can read the problem.
    learner_token = await _register_and_login(app_client, "learner2@example.com")
    detail = await app_client.get(
        f"/api/v1/problems/{slug}",
        headers={"Authorization": f"Bearer {learner_token}"},
    )
    assert detail.status_code == 200
    assert detail.json()["slug"] == slug
    assert "test_cases" not in detail.json()

    listing = await app_client.get(
        "/api/v1/problems",
        headers={"Authorization": f"Bearer {learner_token}"},
    )
    assert listing.status_code == 200
    slugs = {p["slug"] for p in listing.json()}
    assert slug in slugs


@pytest.mark.integration
async def test_create_duplicate_slug_conflicts(
    app_client: AsyncClient,
    base_settings: Settings,
) -> None:
    admin_email = "admin2@example.com"
    await _register_and_login(app_client, admin_email)
    await _promote_to_admin(base_settings, admin_email)
    token = await _register_and_login(app_client, admin_email)

    payload = _problem_payload("dup-slug")
    first = await app_client.post(
        "/api/v1/problems",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert first.status_code == 201
    dup = await app_client.post(
        "/api/v1/problems",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dup.status_code == 409


@pytest.mark.integration
async def test_get_unknown_slug_returns_404(app_client: AsyncClient) -> None:
    token = await _register_and_login(app_client, "learner3@example.com")
    resp = await app_client.get(
        "/api/v1/problems/does-not-exist",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


@pytest.mark.integration
async def test_filter_by_difficulty_and_tag(
    app_client: AsyncClient,
    base_settings: Settings,
) -> None:
    admin_email = "admin3@example.com"
    await _register_and_login(app_client, admin_email)
    await _promote_to_admin(base_settings, admin_email)
    token = await _register_and_login(app_client, admin_email)

    for slug, difficulty, tags in [
        ("filter-easy-a", "easy", ["alpha"]),
        ("filter-medium-a", "medium", ["alpha"]),
        ("filter-easy-b", "easy", ["beta"]),
    ]:
        payload = _problem_payload(slug)
        payload["difficulty"] = difficulty
        payload["tags"] = tags
        r = await app_client.post(
            "/api/v1/problems",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert r.status_code == 201

    learner_token = await _register_and_login(app_client, "learner4@example.com")
    resp = await app_client.get(
        "/api/v1/problems",
        params={"difficulty": "easy", "tag": "alpha"},
        headers={"Authorization": f"Bearer {learner_token}"},
    )
    assert resp.status_code == 200
    slugs = {p["slug"] for p in resp.json()}
    assert "filter-easy-a" in slugs
    assert "filter-medium-a" not in slugs
    assert "filter-easy-b" not in slugs
