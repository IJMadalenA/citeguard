"""HTTP tests for the research API (Phase 4, Task 5)."""

import importlib
import uuid
from pathlib import Path
from typing import Any

import pytest
from django.conf import settings
from django.test import AsyncClient, override_settings

from citeguard.core.contracts import ResearchStatus
from citeguard.features.ingestion.service import IngestionService
from citeguard.features.research.models import ResearchRun
from citeguard.infra.llm.fake import FakeEmbeddingProvider

pytestmark = pytest.mark.django_db(transaction=True)

AUTH_HEADERS = {"X-API-Key": "secret"}
RESEARCH_PATH = "/api/v1/research"
EMBEDDING_DIMENSIONS = 1536
QUESTION = "¿Qué retención aplica POL-001 versión 2.0 a las copias cifradas?"


@pytest.fixture
async def ingested_corpus(corpus_root: Path) -> None:
    """Ingest the real corpus with deterministic fake embeddings."""
    service = IngestionService(FakeEmbeddingProvider(EMBEDDING_DIMENSIONS))
    await service.ingest_path(corpus_root)


class SpyOrchestrator:
    """Captures the arguments the API clamps before delegating to the orchestrator."""

    def __init__(self, run: ResearchRun) -> None:
        self._run = run
        self.captured: dict[str, Any] = {}

    async def run(
        self,
        question: str,
        *,
        max_rounds: int = 2,
        include_deprecated: bool = False,
        max_cost_usd: float | None = None,
    ) -> ResearchRun:
        self.captured = {
            "question": question,
            "max_rounds": max_rounds,
            "include_deprecated": include_deprecated,
            "max_cost_usd": max_cost_usd,
        }
        return self._run


class StubContainer:
    """Minimal container double exposing only the orchestrator the API needs."""

    def __init__(self, orchestrator: SpyOrchestrator) -> None:
        self._orchestrator = orchestrator

    async def orchestrator(self) -> SpyOrchestrator:
        return self._orchestrator


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_research_returns_run_summary_and_audit_trail(
    async_client: AsyncClient, ingested_corpus: None
) -> None:
    response = await async_client.post(
        RESEARCH_PATH,
        data={
            "question": QUESTION,
            "max_retrieval_rounds": 2,
            "include_deprecated": False,
            "max_cost_usd": 0.2,
        },
        content_type="application/json",
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    body = response.json()
    assert {
        "run_id",
        "status",
        "verified_claims",
        "rejected_claims",
        "unanswered_aspects",
        "total_prompt_tokens",
        "total_completion_tokens",
        "estimated_cost_usd",
        "total_latency_ms",
    } <= body.keys()
    assert body["status"] in {"answered", "partial_answer", "insufficient_evidence"}
    run_id = str(uuid.UUID(body["run_id"]))
    assert body["run_id"] == run_id

    detail = await async_client.get(f"{RESEARCH_PATH}/{run_id}", headers=AUTH_HEADERS)

    assert detail.status_code == 200
    audit = detail.json()
    assert audit["run_id"] == run_id
    assert isinstance(audit["traces"], list)
    assert isinstance(audit["claims"], list)


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
@pytest.mark.parametrize("run_id", ["00000000-0000-0000-0000-000000000000", "not-a-uuid"])
async def test_unknown_or_malformed_run_id_returns_404(
    async_client: AsyncClient, run_id: str
) -> None:
    response = await async_client.get(f"{RESEARCH_PATH}/{run_id}", headers=AUTH_HEADERS)

    assert response.status_code == 404


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_research_endpoints_require_api_key(async_client: AsyncClient) -> None:
    run_id = uuid.uuid4()
    detail = await async_client.get(f"{RESEARCH_PATH}/{run_id}")
    submitted = await async_client.post(
        RESEARCH_PATH,
        data={"question": QUESTION},
        content_type="application/json",
    )

    assert detail.status_code == 401
    assert submitted.status_code == 401


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_clamps_retrieval_rounds_and_cost_before_running(
    async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    research_api = importlib.import_module("citeguard.features.research.api")
    run = await ResearchRun.objects.acreate(question=QUESTION, status=ResearchStatus.ANSWERED.value)
    spy = SpyOrchestrator(run)
    monkeypatch.setattr(research_api, "get_container", lambda: StubContainer(spy))

    response = await async_client.post(
        RESEARCH_PATH,
        data={
            "question": QUESTION,
            "max_retrieval_rounds": 99,
            "include_deprecated": True,
            "max_cost_usd": 999,
        },
        content_type="application/json",
        headers=AUTH_HEADERS,
    )

    assert response.status_code == 200
    assert spy.captured["question"] == QUESTION
    assert spy.captured["max_rounds"] == 3
    assert spy.captured["include_deprecated"] is True
    assert spy.captured["max_cost_usd"] == pytest.approx(min(999, settings.MAX_COST_USD))
