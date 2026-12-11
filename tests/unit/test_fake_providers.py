"""Deterministic fake provider tests (Phase 2, Task 1)."""

import math
import time

import pytest
from citeguard.infra.llm.fake import FakeEmbeddingProvider, FakeLLMProvider
from citeguard.infra.protocols import LLMResult

from citeguard.core.contracts import CoverageLevel, QueryPlan, RetrievalGrade, SubQuery


def _dot(left: list[float], right: list[float]) -> float:
    return math.fsum(a * b for a, b in zip(left, right, strict=True))


def _sample_plan() -> QueryPlan:
    subquery = SubQuery(subquery_id="s1", semantic_query="retention policy")
    return QueryPlan(subqueries=[subquery], rationale="single retention lookup")


async def test_embedding_is_deterministic_normalized_and_sized():
    provider = FakeEmbeddingProvider(dimensions=64)

    first = await provider.embed(["retención 365 días", "ñandú unicode ✓"])
    second = await provider.embed(["retención 365 días", "ñandú unicode ✓"])

    assert first == second
    assert len(first) == 2
    for vector in first:
        assert len(vector) == 64
        assert all(math.isfinite(value) for value in vector)
        norm = math.sqrt(math.fsum(value * value for value in vector))
        assert math.isclose(norm, 1.0, rel_tol=1e-6, abs_tol=1e-6)


async def test_embedding_similar_texts_score_higher_than_unrelated():
    provider = FakeEmbeddingProvider(dimensions=256)

    similar_a, similar_b, unrelated = await provider.embed(
        [
            "retención de datos 365 días",
            "retención de datos 365 días",
            "firma hmac webhooks",
        ]
    )

    assert _dot(similar_a, similar_b) > _dot(similar_a, unrelated)


async def test_embedding_empty_batch_returns_empty_list():
    provider = FakeEmbeddingProvider(dimensions=64)

    assert await provider.embed([]) == []


async def test_fake_llm_returns_programmed_structured_output_and_records_call():
    provider = FakeLLMProvider()
    plan = _sample_plan()
    provider.enqueue("QueryPlan", plan)

    result = await provider.complete_structured(
        "gpt-4o-mini",
        [{"role": "user", "content": "plan the lookup"}],
        QueryPlan,
    )

    assert isinstance(result, LLMResult)
    assert result.value == plan
    assert result.model == "gpt-4o-mini"
    assert result.prompt_tokens > 0
    assert result.completion_tokens > 0
    assert result.latency_ms >= 0
    assert result.cost_usd >= 0
    assert len(provider.calls) == 1


def test_llm_result_exposes_accounting_fields():
    result = LLMResult(
        value="payload",
        prompt_tokens=11,
        completion_tokens=7,
        latency_ms=1.5,
        cost_usd=0.0002,
        model="fake-model",
    )

    assert result.value == "payload"
    assert result.prompt_tokens == 11
    assert result.completion_tokens == 7
    assert result.latency_ms == 1.5
    assert result.cost_usd == 0.0002
    assert result.model == "fake-model"


async def test_fake_llm_applies_per_schema_latency():
    provider = FakeLLMProvider(latency_by_schema={"RetrievalGrade": 0.15})
    grade = RetrievalGrade(
        relevant_chunk_ids=[],
        coverage=CoverageLevel.SUFFICIENT,
        missing_information="",
    )
    provider.enqueue("RetrievalGrade", grade)

    started = time.perf_counter()
    result = await provider.complete_structured("gpt-4o-mini", [], RetrievalGrade)
    elapsed = time.perf_counter() - started

    assert result.value == grade
    assert elapsed >= 0.14
    assert result.latency_ms >= 140


async def test_fake_llm_raises_programmed_error():
    provider = FakeLLMProvider()
    provider.enqueue_error("QueryPlan", RuntimeError("synthetic planner failure"))

    with pytest.raises(RuntimeError, match="synthetic planner failure"):
        await provider.complete_structured("gpt-4o-mini", [], QueryPlan)
