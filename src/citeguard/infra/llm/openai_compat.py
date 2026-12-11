"""OpenAI-compatible structured-output provider over httpx."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Sequence

import httpx
from pydantic import BaseModel, ValidationError

from citeguard.infra.llm.pricing import estimate_cost
from citeguard.infra.protocols import LLMMessage, LLMResult

_MAX_ATTEMPTS = 2
_MAX_RETRY_SLEEP_S = 30.0


class LLMProviderError(Exception):
    """Raised when the provider cannot produce a valid structured response."""


def _retry_after_seconds(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after")
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


class OpenAICompatProvider:
    """Chat-completions client with strict JSON-schema output and one retry."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._endpoint = f"{base_url.rstrip('/')}/chat/completions"
        self._api_key = api_key
        self._owns_client = client is None
        self._client = client if client is not None else httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        """Close the internally created client, never an injected one."""
        if self._owns_client:
            await self._client.aclose()

    async def complete_structured[T: BaseModel](
        self,
        model: str,
        messages: Sequence[LLMMessage],
        schema: type[T],
    ) -> LLMResult[T]:
        payload = {
            "model": model,
            "messages": list(messages),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema.__name__,
                    "schema": schema.model_json_schema(),
                    "strict": True,
                },
            },
        }
        started = time.perf_counter()
        last_error = "no request attempted"
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            retry_after: float | None = None
            try:
                response = await self._client.post(
                    self._endpoint,
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    json=payload,
                )
            except httpx.TimeoutException as error:
                last_error = f"timeout: {error}"
            else:
                if response.is_success:
                    try:
                        data = response.json()
                        content = data["choices"][0]["message"]["content"]
                        value = schema.model_validate_json(content)
                    except (KeyError, IndexError, TypeError, ValidationError, ValueError) as error:
                        last_error = f"invalid structured response: {error}"
                    else:
                        usage = data.get("usage") or {}
                        prompt_tokens = int(usage.get("prompt_tokens", 0))
                        completion_tokens = int(usage.get("completion_tokens", 0))
                        return LLMResult(
                            value=value,
                            prompt_tokens=prompt_tokens,
                            completion_tokens=completion_tokens,
                            latency_ms=(time.perf_counter() - started) * 1000.0,
                            cost_usd=estimate_cost(model, prompt_tokens, completion_tokens),
                            model=model,
                        )
                elif response.status_code == 429 or response.status_code >= 500:
                    last_error = f"HTTP {response.status_code}: {response.text}"
                    retry_after = _retry_after_seconds(response)
                else:
                    raise LLMProviderError(f"HTTP {response.status_code}: {response.text}")
            if attempt < _MAX_ATTEMPTS and retry_after is not None:
                await asyncio.sleep(min(max(retry_after, 0.0), _MAX_RETRY_SLEEP_S))
        raise LLMProviderError(f"LLM request failed after {_MAX_ATTEMPTS} attempts: {last_error}")
