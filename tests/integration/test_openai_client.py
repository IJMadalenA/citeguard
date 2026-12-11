"""OpenAI-compatible provider tests over httpx.MockTransport (Phase 3, Task 7)."""

import json

import httpx
import pytest
from citeguard.infra.llm.openai_compat import LLMProviderError, OpenAICompatProvider

from citeguard.core.contracts import QueryPlan
from citeguard.infra.protocols import LLMResult

BASE_URL = "https://api.test/v1"
API_KEY = "secret"
MODEL = "gpt-4o-mini"
MESSAGES = [
    {"role": "system", "content": "Eres el planificador."},
    {"role": "user", "content": "¿Qué retención aplica a POL-001?"},
]
PLAN = {
    "subqueries": [
        {
            "subquery_id": "s1",
            "semantic_query": "retention policy for POL-001",
            "lexical_keywords": ["POL-001"],
            "filters": {"doc_status": "active", "category": None, "doc_ids": []},
        }
    ],
    "rationale": "Single focused subquery for the retention question.",
}


def _chat_response(content: str) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "created": 0,
            "model": MODEL,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": content},
                    "finish_reason": "stop",
                }
            ],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        },
    )


async def test_valid_response_returns_parsed_plan_and_accounting() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return _chat_response(json.dumps(PLAN, ensure_ascii=False))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatProvider(
            base_url=BASE_URL,
            api_key=API_KEY,
            timeout=30.0,
            client=client,
        )
        result = await provider.complete_structured(MODEL, MESSAGES, QueryPlan)

    assert len(requests) == 1
    assert isinstance(result, LLMResult)
    assert result.value == QueryPlan.model_validate(PLAN)
    assert result.prompt_tokens == 10
    assert result.completion_tokens == 5
    assert result.cost_usd > 0
    assert result.model == MODEL
    assert result.latency_ms >= 0

    request = requests[0]
    assert request.method == "POST"
    assert request.url.host == "api.test"
    assert request.url.path == "/v1/chat/completions"
    assert request.headers["authorization"] == f"Bearer {API_KEY}"

    body = json.loads(request.content)
    assert body["model"] == MODEL
    assert body["messages"] == MESSAGES
    response_format = body["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["name"] == "QueryPlan"
    assert "subqueries" in response_format["json_schema"]["schema"]["properties"]


async def test_malformed_json_then_valid_json_retries_once() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if len(requests) == 1:
            return _chat_response("this is not json")
        return _chat_response(json.dumps(PLAN, ensure_ascii=False))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatProvider(
            base_url=BASE_URL,
            api_key=API_KEY,
            timeout=30.0,
            client=client,
        )
        result = await provider.complete_structured(MODEL, MESSAGES, QueryPlan)

    assert len(requests) == 2
    assert result.value == QueryPlan.model_validate(PLAN)


async def test_rate_limit_then_success_retries_once() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(429, headers={"retry-after": "0"})
        return _chat_response(json.dumps(PLAN, ensure_ascii=False))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatProvider(
            base_url=BASE_URL,
            api_key=API_KEY,
            timeout=30.0,
            client=client,
        )
        result = await provider.complete_structured(MODEL, MESSAGES, QueryPlan)

    assert len(requests) == 2
    assert result.value == QueryPlan.model_validate(PLAN)


async def test_client_error_is_not_retried() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(400, json={"error": {"message": "bad request"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatProvider(
            base_url=BASE_URL,
            api_key=API_KEY,
            timeout=30.0,
            client=client,
        )
        with pytest.raises(LLMProviderError):
            await provider.complete_structured(MODEL, MESSAGES, QueryPlan)

    assert len(requests) == 1


async def test_read_timeout_raises_provider_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("synthetic read timeout", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatProvider(
            base_url=BASE_URL,
            api_key=API_KEY,
            timeout=30.0,
            client=client,
        )
        with pytest.raises(LLMProviderError):
            await provider.complete_structured(MODEL, MESSAGES, QueryPlan)


async def test_always_invalid_json_raises_after_two_attempts() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return _chat_response("still not json")

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        provider = OpenAICompatProvider(
            base_url=BASE_URL,
            api_key=API_KEY,
            timeout=30.0,
            client=client,
        )
        with pytest.raises(LLMProviderError):
            await provider.complete_structured(MODEL, MESSAGES, QueryPlan)

    assert len(requests) == 2
