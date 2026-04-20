from __future__ import annotations

# Thin async HTTP client for Ollama at http://localhost:11434 (or wherever
# OLLAMA_BASE_URL points). Ollama is the ONLY inference backend — see
# AGENTS.md §1 — so this module has no provider abstraction on purpose.
#
# We talk to /api/generate with stream=false and extract the `response`
# field. Streaming support can land if/when the frontend actually wants
# it; today's hint service is request/response.
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class OllamaError(RuntimeError):
    """Raised for any failure reaching Ollama or parsing its response."""


class OllamaClient:
    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float = 60.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = timeout_seconds
        # Injectable transport lets tests use httpx.MockTransport without
        # a live Ollama. Prod leaves it None and httpx picks the default.
        self._transport = transport

    @property
    def model(self) -> str:
        return self._model

    async def generate(self, prompt: str, *, system: str | None = None) -> str:
        """Single-turn text generation. Returns the stripped response body."""
        payload: dict[str, Any] = {
            "model": self._model,
            "prompt": prompt,
            "stream": False,
        }
        if system:
            payload["system"] = system

        try:
            async with httpx.AsyncClient(
                timeout=self._timeout,
                transport=self._transport,
            ) as client:
                resp = await client.post(f"{self._base_url}/api/generate", json=payload)
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPError as e:
            logger.warning("Ollama request failed: %s", e)
            raise OllamaError(f"Ollama request failed: {e}") from e

        text = body.get("response")
        if not isinstance(text, str):
            raise OllamaError("Ollama response missing string 'response' field")
        return text.strip()
