from __future__ import annotations

# Unit tests for the HintService + OllamaClient plumbing. Uses
# httpx.MockTransport to stand in for the local Ollama daemon and
# fakeredis to stand in for Redis — keeps the tests fast and deterministic
# without requiring either service to be up.
import json
from typing import Any

import fakeredis.aioredis
import httpx
import pytest

from app.db.models.learner_session import Aggressiveness
from app.db.models.problem import Difficulty, Problem
from app.services.hint_service import HintService, _normalize_code, clamp_level
from app.services.ollama_client import OllamaClient, OllamaError


def _fake_problem() -> Problem:
    # Transient Problem (never attached to a session). The service only reads
    # `id` for the cache key and `description` for the prompt; the ORM
    # constructor is enough to set up instrumented attribute state.
    return Problem(
        id=42,
        slug="two-sum",
        title="Two Sum",
        difficulty=Difficulty.easy,
        description="Return indices of two nums summing to target.",
        tags=["array"],
        starter_code={"python": "def two_sum(...): ..."},
        test_cases=[],
    )


def _ollama_transport(responses: list[str]) -> httpx.MockTransport:
    """Transport that returns successive canned responses from the queue."""
    queue = list(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/generate"
        body = json.loads(request.content)
        assert body["stream"] is False
        assert "prompt" in body
        return httpx.Response(200, json={"response": queue.pop(0), "done": True})

    return httpx.MockTransport(handler)


def _ollama_error_transport() -> httpx.MockTransport:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "model not loaded"})

    return httpx.MockTransport(handler)


async def _build_service(responses: list[str]) -> tuple[HintService, Any]:
    ollama = OllamaClient(
        base_url="http://ollama.test",
        model="qwen2.5-coder:7b",
        transport=_ollama_transport(responses),
    )
    redis = fakeredis.aioredis.FakeRedis()
    svc = HintService(ollama, redis)
    return svc, redis


def test_normalize_code_collapses_whitespace_and_strips_comments() -> None:
    raw = """
def f(x):
    # comment explaining things
    y = x + 1   # trailing comment
    return y
"""
    normed = _normalize_code(raw)
    assert "#" not in normed
    assert "  " not in normed
    assert normed == "def f(x): y = x + 1 return y"


def test_clamp_level_bounds() -> None:
    assert clamp_level(-1) == 0
    assert clamp_level(0) == 0
    assert clamp_level(3) == 3
    assert clamp_level(5) == 5
    assert clamp_level(99) == 5


@pytest.mark.asyncio
async def test_get_hint_calls_ollama_and_caches() -> None:
    svc, _redis = await _build_service(["- Consider using a hash map."])
    problem = _fake_problem()

    first = await svc.get_hint(
        problem=problem,
        code="def two_sum(nums, target): pass",
        aggressiveness=Aggressiveness.balanced,
        level=1,
    )
    assert first.level == 1
    assert first.cached is False
    assert "hash map" in first.content.lower()

    # Second identical call must hit the cache — no more transport responses
    # are queued so any miss would raise IndexError from the queue.
    second = await svc.get_hint(
        problem=problem,
        code="def two_sum(nums, target): pass",
        aggressiveness=Aggressiveness.balanced,
        level=1,
    )
    assert second.cached is True
    assert second.content == first.content


@pytest.mark.asyncio
async def test_get_hint_cache_key_ignores_comment_only_edits() -> None:
    svc, _redis = await _build_service(["nudge text"])
    problem = _fake_problem()

    a = await svc.get_hint(
        problem=problem,
        code="def f(x):\n    # first draft\n    return x",
        aggressiveness=Aggressiveness.balanced,
        level=1,
    )
    # Only the comment changed; normalized form is identical → cache hit.
    b = await svc.get_hint(
        problem=problem,
        code="def f(x):\n    # second draft\n    return x",
        aggressiveness=Aggressiveness.balanced,
        level=1,
    )
    assert a.cached is False
    assert b.cached is True


@pytest.mark.asyncio
async def test_get_hint_cache_key_differs_by_level() -> None:
    svc, _redis = await _build_service(["level-1 hint", "level-2 hint"])
    problem = _fake_problem()
    code = "def f(): pass"

    l1 = await svc.get_hint(
        problem=problem, code=code, aggressiveness=Aggressiveness.balanced, level=1
    )
    l2 = await svc.get_hint(
        problem=problem, code=code, aggressiveness=Aggressiveness.balanced, level=2
    )
    assert l1.content != l2.content
    assert l1.cached is False and l2.cached is False


@pytest.mark.asyncio
async def test_get_hint_cache_key_differs_by_aggressiveness() -> None:
    svc, _redis = await _build_service(["subtle reply", "explicit reply"])
    problem = _fake_problem()
    code = "def f(): pass"

    s = await svc.get_hint(
        problem=problem, code=code, aggressiveness=Aggressiveness.subtle, level=1
    )
    e = await svc.get_hint(
        problem=problem, code=code, aggressiveness=Aggressiveness.explicit, level=1
    )
    assert s.content != e.content


@pytest.mark.asyncio
async def test_get_hint_clamps_out_of_range_level() -> None:
    svc, _redis = await _build_service(["full explanation text"])
    problem = _fake_problem()

    result = await svc.get_hint(
        problem=problem,
        code="def f(): pass",
        aggressiveness=Aggressiveness.balanced,
        level=99,
    )
    assert result.level == 5


@pytest.mark.asyncio
async def test_ollama_client_surfaces_http_errors() -> None:
    client = OllamaClient(
        base_url="http://ollama.test",
        model="qwen2.5-coder:7b",
        transport=_ollama_error_transport(),
    )
    with pytest.raises(OllamaError):
        await client.generate("anything")
