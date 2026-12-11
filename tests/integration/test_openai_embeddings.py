"""OpenAI-compatible embeddings provider tests over httpx.MockTransport (Phase 4, Task 1)."""

import json
import math

import httpx
import pytest
from citeguard.infra.llm.embeddings import EmbeddingProviderError, OpenAICompatEmbeddingProvider

BASE_URL = "https://api.test/v1"
API_KEY = "secret"
MODEL = "text-embedding-3-small"
DIMENSIONS = 4
TEXTS = ["texto uno", "texto dos"]


def _norm(vector: list[float]) -> float:
    return math.sqrt(math.fsum(value * value for value in vector))


def _embedding_response(vectors: list[list[float]]) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "object": "list",
            "data": [
                {"object": "embedding", "index": index, "embedding": vector}
                for index, vector in enumerate(vectors)
            ],
            "model": MODEL,
            "usage": {"prompt_tokens": 4, "total_tokens": 4},
        },
    )


def _make_provider(client: httpx.AsyncClient) -> OpenAICompatEmbeddingProvider:
    return OpenAICompatEmbeddingProvider(
        base_url=BASE_URL,
        api_key=API_KEY,
        model=MODEL,
        dimensions=DIMENSIONS,
        timeout=30.0,
        client=client,
    )


async def test_embed_sends_batch_request_and_returns_exact_dimensions() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return _embedding_response([[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        vectors = await _make_provider(client).embed(TEXTS)

    assert len(vectors) == len(TEXTS)
    assert all(len(vector) == DIMENSIONS for vector in vectors)
    assert all(math.isclose(_norm(vector), 1.0, rel_tol=1e-6, abs_tol=1e-6) for vector in vectors)

    assert len(requests) == 1
    request = requests[0]
    assert request.method == "POST"
    assert request.url.host == "api.test"
    assert request.url.path == "/v1/embeddings"
    assert request.headers["authorization"] == f"Bearer {API_KEY}"
    body = json.loads(request.content)
    assert body["model"] == MODEL
    assert body["input"] == TEXTS
    assert body["dimensions"] == DIMENSIONS


async def test_embed_normalizes_vectors_returned_by_provider() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return _embedding_response([[3.0, 4.0, 0.0, 0.0], [0.0, -2.0, 0.0, 0.0]])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        vectors = await _make_provider(client).embed(TEXTS)

    assert vectors[0] == pytest.approx([0.6, 0.8, 0.0, 0.0], abs=1e-9)
    assert vectors[1] == pytest.approx([0.0, -1.0, 0.0, 0.0], abs=1e-9)
    assert all(math.isclose(_norm(vector), 1.0, rel_tol=1e-6, abs_tol=1e-6) for vector in vectors)


async def test_rate_limit_then_success_retries_once() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        return _embedding_response([[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0]])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        vectors = await _make_provider(client).embed(TEXTS)

    assert len(requests) == 2
    assert len(vectors) == len(TEXTS)


async def test_malformed_json_is_retried_then_raises_provider_error() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, text="not-json")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(EmbeddingProviderError):
            await _make_provider(client).embed(TEXTS)

    assert len(requests) == 2


async def test_client_error_is_not_retried() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(400, json={"error": {"message": "bad request"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(EmbeddingProviderError):
            await _make_provider(client).embed(TEXTS)

    assert len(requests) == 1


async def test_read_timeout_raises_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("synthetic read timeout", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(EmbeddingProviderError):
            await _make_provider(client).embed(TEXTS)
