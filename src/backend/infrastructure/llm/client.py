"""OpenAI-compatible LLM client for the v2 platform.

Used to generate narrative documentation, architecture explanations, and
recommendations. When the LLM is not configured or a call fails, callers
fall back to deterministic, structure-derived output instead of failing.
"""

from __future__ import annotations

import logging

import httpx

logger = logging.getLogger(__name__)


class LLMClient:
    """Thin wrapper over an OpenAI-compatible /chat/completions endpoint."""

    def __init__(
        self,
        api_base_url: str | None,
        api_key: str | None,
        model: str | None,
        timeout: float = 60.0,
    ) -> None:
        self._base = api_base_url
        self._key = api_key
        self._model = model
        self._timeout = timeout

    @property
    def enabled(self) -> bool:
        return bool(self._base and self._key and self._model)

    def complete(
        self,
        system: str,
        user: str,
        *,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> str | None:
        """Return the model's text, or None if disabled or the call fails."""
        if not self.enabled:
            return None
        try:
            resp = httpx.post(
                f"{self._base.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {self._key}"},
                json={
                    "model": self._model,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                },
                timeout=self._timeout,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            return content.strip() if isinstance(content, str) else None
        except Exception as exc:  # noqa: BLE001 - graceful degradation
            logger.warning("LLM completion failed, falling back to template: %s", exc)
            return None
