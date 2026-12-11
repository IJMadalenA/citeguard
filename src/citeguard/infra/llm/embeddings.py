"""OpenAI-compatible embeddings provider over httpx."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Sequence

import httpx

_MAX_ATTEMPTS = 2
_MAX_RETRY_SLEEP_S = 30.0


class EmbeddingProviderError(Exception):
    """Raised when the provider cannot produce valid embedding vectors."""


def _retry_after_seconds(response: httpx.Response) -> float | None:
    value = response.headers.get("retry-after")
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _normalized(vector: list[float]) -> list[float]:
    norm = math.sqrt(math.fsum(value * value for value in vector))
    if norm == 0.0:
        raise ValueError("cannot L2-normalize a zero vector")
    return [value / norm for value in vector]


class OpenAICompatEmbeddingProvider:
    """Embeddings client that retries once and L2-normalizes each vector.

    The client normalizes because not every OpenAI-compatible server guarantees
    unit-length vectors; callers can rely on cosine similarity directly.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        dimensions: int,
        timeout: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._endpoint = f"{base_url.rstrip('/')}/embeddings"
        self._api_key = api_key
        self._model = model
        self._dimensions = dimensions
        self._owns_client = client is None
        self._client = client if client is not None else httpx.AsyncClient(timeout=timeout)

    async def aclose(self) -> None:
        """Close the internally created client, never an injected one."""
        if self._owns_client:
            await self._client.aclose()

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        payload = {
            "model": self._model,
            "input": list(texts),
            "dimensions": self._dimensions,
        }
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
                        entries = sorted(data["data"], key=lambda entry: entry["index"])
                        vectors = [
                            [float(value) for value in entry["embedding"]] for entry in entries
                        ]
                        if len(vectors) != len(texts):
                            raise ValueError(
                                f"expected {len(texts)} embeddings, got {len(vectors)}"
                            )
                        if any(len(vector) != self._dimensions for vector in vectors):
                            raise ValueError(f"embeddings must have {self._dimensions} dimensions")
                        normalized = [_normalized(vector) for vector in vectors]
                    except (KeyError, TypeError, ValueError) as error:
                        last_error = f"invalid embedding response: {error}"
                    else:
                        return normalized
                elif response.status_code == 429 or response.status_code >= 500:
                    last_error = f"HTTP {response.status_code}: {response.text}"
                    retry_after = _retry_after_seconds(response)
                else:
                    raise EmbeddingProviderError(f"HTTP {response.status_code}: {response.text}")
            if attempt < _MAX_ATTEMPTS and retry_after is not None:
                await asyncio.sleep(min(max(retry_after, 0.0), _MAX_RETRY_SLEEP_S))
        raise EmbeddingProviderError(
            f"embeddings request failed after {_MAX_ATTEMPTS} attempts: {last_error}"
        )
