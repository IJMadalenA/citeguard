"""HTTP tests for dashboard aggregate, detail and document endpoints."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from django.test import AsyncClient, override_settings

from citeguard.features.ingestion.models import DocumentChunk
from citeguard.features.ingestion.service import IngestionService
from citeguard.features.research.models import ResearchRun
from citeguard.infra.llm.fake import FakeEmbeddingProvider

pytestmark = pytest.mark.django_db(transaction=True)

AUTH_HEADERS = {"X-API-Key": "secret"}
EMBEDDING_DIMENSIONS = 1536


async def _create_run(
    *,
    question: str = "¿Qué retención aplica POL-001?",
    status: str = "answered",
    verified: int = 1,
    rejected: int = 0,
    tokens: int = 100,
    cost: str = "0.01",
    latency: int = 42,
) -> ResearchRun:
    claim = {"claim_id": "c1", "statement": "Retention is 365 days.", "citations": []}
    return await ResearchRun._default_manager.acreate(
        question=question,
        status=status,
        verified_claims=[claim] * verified,
        rejected_claims=[claim] * rejected,
        total_prompt_tokens=tokens // 2,
        total_completion_tokens=tokens // 2,
        estimated_cost_usd=cost,
        total_latency_ms=latency,
    )


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_list_research_returns_paginated_items(async_client: AsyncClient) -> None:
    await _create_run(question="first question", latency=10)
    await _create_run(question="second question", status="partial_answer", latency=30)

    response = await async_client.get("/api/v1/research?limit=1&offset=0", headers=AUTH_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["limit"] == 1
    assert len(body["items"]) == 1
    assert body["items"][0]["question"] in {"first question", "second question"}
    assert body["items"][0]["total_tokens"] == 100


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_list_research_filters_status_and_text(async_client: AsyncClient) -> None:
    await _create_run(question="retention policy")
    await _create_run(question="webhook signing", status="insufficient_evidence")

    response = await async_client.get(
        "/api/v1/research?status=insufficient_evidence&q=webhook", headers=AUTH_HEADERS
    )

    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    assert items[0]["status"] == "insufficient_evidence"
    assert items[0]["question"] == "webhook signing"


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_stats_aggregates_runs(async_client: AsyncClient) -> None:
    await _create_run(status="answered", latency=10, tokens=100, cost="0.02")
    await _create_run(status="partial_answer", latency=30, tokens=300, cost="0.04")
    await _create_run(status="insufficient_evidence", latency=20, tokens=200, cost="0.01")

    response = await async_client.get("/api/v1/stats", headers=AUTH_HEADERS)

    assert response.status_code == 200
    body = response.json()
    assert body["total_runs"] == 3
    assert body["total_tokens"] == 600
    assert body["avg_latency_ms"] == 20.0
    assert body["p50_latency_ms"] == 20.0
    counts = {item["status"]: item["count"] for item in body["runs_by_status"]}
    assert counts["answered"] == 1
    assert counts["partial_answer"] == 1
    assert counts["insufficient_evidence"] == 1


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_document_detail_returns_versions_and_chunks(
    async_client: AsyncClient, corpus_root: Path
) -> None:
    await IngestionService(FakeEmbeddingProvider(EMBEDDING_DIMENSIONS)).ingest_path(corpus_root)

    response = await async_client.get("/api/v1/documents/POL-001", headers=AUTH_HEADERS)

    assert response.status_code == 200
    versions = response.json()
    assert {version["version"] for version in versions} == {"1.0", "2.0"}
    assert all(version["chunk_count"] > 0 for version in versions)
    assert all(version["chunks"] for version in versions)


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_document_detail_returns_404(async_client: AsyncClient) -> None:
    response = await async_client.get("/api/v1/documents/UNKNOWN-999", headers=AUTH_HEADERS)
    assert response.status_code == 404


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_research_detail_includes_evidence(
    async_client: AsyncClient, corpus_root: Path
) -> None:
    await IngestionService(FakeEmbeddingProvider(EMBEDDING_DIMENSIONS)).ingest_path(corpus_root)
    chunk = await DocumentChunk._default_manager.filter(document__doc_id="RFC-004").afirst()
    assert chunk is not None
    run = await ResearchRun._default_manager.acreate(
        question="encryption at rest",
        status="answered",
        evidence_chunk_ids=[str(chunk.id)],
    )

    response = await async_client.get(f"/api/v1/research/{run.id}", headers=AUTH_HEADERS)

    assert response.status_code == 200
    evidence = response.json()["evidence"]
    assert len(evidence) == 1
    assert evidence[0]["chunk_id"] == str(chunk.id)
    assert evidence[0]["doc_id"] == "RFC-004"
    assert evidence[0]["content"] == chunk.content


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_latest_eval_returns_report(async_client: AsyncClient, tmp_path: Path) -> None:
    report = {"case_count": 20, "passed": True, "metrics": {"recall_at_6": 1.0}}
    path = tmp_path / "report.json"
    path.write_text(json.dumps(report), encoding="utf-8")

    with override_settings(EVAL_REPORT_PATH=path):
        response = await async_client.get("/api/v1/evals/latest", headers=AUTH_HEADERS)

    assert response.status_code == 200
    assert response.json() == report


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_latest_eval_returns_404_without_report(
    async_client: AsyncClient, tmp_path: Path
) -> None:
    with override_settings(EVAL_REPORT_PATH=tmp_path / "missing.json"):
        response = await async_client.get("/api/v1/evals/latest", headers=AUTH_HEADERS)

    assert response.status_code == 404


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_dashboard_endpoints_require_api_key(async_client: AsyncClient) -> None:
    for path in ("/api/v1/stats", "/api/v1/evals/latest", "/api/v1/research"):
        response = await async_client.get(path)
        assert response.status_code == 401
