"""Dataset evaluation runner producing JSON and Markdown reports (Phase 5)."""

import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast
from uuid import UUID

from django.db import connection
from psycopg.conninfo import make_conninfo

from citeguard.config.container import Container
from citeguard.config.env import Settings
from citeguard.core.contracts import SubQuery
from citeguard.evals.metrics import (
    abstention_accuracy,
    citation_integrity,
    mean_reciprocal_rank,
    percentile,
    recall_at_k,
)
from citeguard.evals.scripted import ScriptedLLMProvider, ScriptedProviderError
from citeguard.features.ingestion.models import DocumentChunk
from citeguard.features.ingestion.repository import DjangoDocumentRepository
from citeguard.features.ingestion.service import IngestionService
from citeguard.features.research.models import ResearchRun
from citeguard.features.research.repository import DjangoResearchRepository, RunAuditView
from citeguard.features.research.service import OrchestratorSettings, ResearchOrchestrator
from citeguard.infra.llm.fake import FakeEmbeddingProvider
from citeguard.infra.postgres.hybrid_search import PostgresHybridSearchStore
from citeguard.infra.protocols import EmbeddingProvider

_EMBEDDING_DIMENSIONS = 1536
_FAKE_SETTINGS = OrchestratorSettings(max_tokens_per_run=1_000_000, max_cost_usd=1.0)


@dataclass(slots=True)
class EvalReport:
    """Result of one evaluation run and the report files it wrote."""

    case_count: int
    metrics: dict[str, float]
    passed: bool
    json_path: Path
    markdown_path: Path
    rows: list[dict[str, Any]]


async def run_dataset(
    dataset_path: Path,
    *,
    output_dir: Path = Path("evals/reports"),
    limit: int | None = None,
    provider: str = "fake",
) -> EvalReport:
    """Evaluate every dataset case with the selected provider and write reports."""
    cases = _load_cases(dataset_path)
    if limit is not None:
        cases = cases[:limit]

    if provider == "fake":
        rows = await _run_fake(cases)
    elif provider == "openai":
        rows = await _run_openai(cases)
    else:
        raise ValueError(f"unknown evaluation provider: {provider}")

    metrics = _aggregate(rows)
    passed = metrics["citation_integrity"] == 1.0 and metrics["abstention_accuracy"] == 1.0
    json_path, markdown_path = _write_reports(
        output_dir, case_count=len(rows), metrics=metrics, passed=passed, rows=rows
    )
    return EvalReport(
        case_count=len(rows),
        metrics=metrics,
        passed=passed,
        json_path=json_path,
        markdown_path=markdown_path,
        rows=rows,
    )


def _load_cases(dataset_path: Path) -> list[dict[str, Any]]:
    payload = json.loads(dataset_path.read_text(encoding="utf-8"))
    cases = payload["cases"] if isinstance(payload, dict) else payload
    return list(cast("list[dict[str, Any]]", cases))


def _corpus_root() -> Path:
    return Path(__file__).resolve().parents[3] / "corpus"


def _postgres_dsn() -> str:
    """Build a psycopg DSN for the database Django is currently using."""
    config = connection.settings_dict
    return make_conninfo(
        host=str(config["HOST"] or "127.0.0.1"),
        port=str(config["PORT"] or 5432),
        dbname=str(config["NAME"]),
        user=str(config["USER"]),
        password=str(config["PASSWORD"]),
        connect_timeout=5,
    )


async def _resolve_quote(doc_id: str, quote: str) -> UUID:
    chunk = await DocumentChunk._default_manager.filter(
        document__doc_id=doc_id, content__contains=quote
    ).afirst()
    if chunk is None:
        raise ScriptedProviderError(f"unresolved quote for {doc_id}: {quote!r}")
    return cast("UUID", chunk.id)


async def _run_fake(cases: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    embeddings = FakeEmbeddingProvider(_EMBEDDING_DIMENSIONS)
    await IngestionService(embeddings).ingest_path(_corpus_root())
    store = PostgresHybridSearchStore(_postgres_dsn())
    await store.open()
    try:
        runs = DjangoResearchRepository()
        documents = DjangoDocumentRepository()
        return await _collect_rows(
            cases,
            lambda case: ResearchOrchestrator(
                ScriptedLLMProvider(case["script"], _resolve_quote),
                embeddings,
                store,
                documents,
                runs,
                _FAKE_SETTINGS,
            ),
            runs,
            embeddings=embeddings,
            store=store,
        )
    finally:
        await store.close()


async def _run_openai(cases: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    settings = Settings(llm_provider="openai")
    if not settings.llm_api_key.get_secret_value():
        raise RuntimeError("provider 'openai' requires LLM_API_KEY to be set")
    container = Container(settings)
    try:
        await container.ingestion.ingest_path(_corpus_root())
        store: PostgresHybridSearchStore = await container.search()
        orchestrator = await container.orchestrator()
        return await _collect_rows(
            cases,
            lambda case: orchestrator,
            container.runs,
            embeddings=container.embeddings,
            store=store,
        )
    finally:
        await container.aclose()


async def _collect_rows(
    cases: Sequence[dict[str, Any]],
    orchestrator_for: Callable[[dict[str, Any]], ResearchOrchestrator],
    runs: DjangoResearchRepository,
    *,
    embeddings: EmbeddingProvider,
    store: PostgresHybridSearchStore,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for case in cases:
        orchestrator = orchestrator_for(case)
        run = await orchestrator.run(str(case["question"]), max_rounds=2)
        view = await runs.get_run(run.id)
        if view is None:
            raise RuntimeError(f"missing audit view for case {case['id']}")
        rows.append(await _build_row(case, run, view, embeddings=embeddings, store=store))
    return rows


async def _build_row(
    case: Mapping[str, Any],
    run: ResearchRun,
    view: RunAuditView,
    *,
    embeddings: EmbeddingProvider,
    store: PostgresHybridSearchStore,
) -> dict[str, Any]:
    expected_doc_ids = list(cast("list[str]", case["expected_doc_ids"]))
    trace_chunk_ids = [chunk_id for trace in view.traces for chunk_id in trace.retrieved_chunk_ids]
    doc_by_chunk = await _doc_ids_for_chunks(trace_chunk_ids)
    retrieved_doc_ids: list[str] = []
    for chunk_id in trace_chunk_ids:
        doc_id = doc_by_chunk.get(chunk_id)
        if doc_id is not None and doc_id not in retrieved_doc_ids:
            retrieved_doc_ids.append(doc_id)
    retrieved_doc_ids = retrieved_doc_ids[:6]

    citations = [citation for claim in view.claims for citation in claim.valid_citations]
    contents = await _chunk_contents([str(citation["chunk_id"]) for citation in citations])

    first_subquery = SubQuery.model_validate(case["script"]["subqueries"][0])
    embedding = (await embeddings.embed([first_subquery.semantic_query]))[0]
    dense_hits = await store.search(first_subquery, embedding, mode="dense")
    hybrid_hits = await store.search(first_subquery, embedding, mode="hybrid")
    dense_doc_ids = [chunk.doc_id for chunk in dense_hits][:6]
    hybrid_doc_ids = [chunk.doc_id for chunk in hybrid_hits][:6]

    claim_statuses = [claim.status for claim in view.claims]
    return {
        "id": str(case["id"]),
        "category": str(case["category"]),
        "question": str(case["question"]),
        "expected_doc_ids": expected_doc_ids,
        "retrieved_doc_ids": retrieved_doc_ids,
        "recall_at_6": recall_at_k(expected_doc_ids, retrieved_doc_ids),
        "mrr": mean_reciprocal_rank(expected_doc_ids, retrieved_doc_ids),
        "citation_integrity": citation_integrity(citations, contents),
        "expected_status": str(case["expected_status"]),
        "status": run.status,
        "latency_ms": run.total_latency_ms,
        "rounds": max((trace.round_number for trace in view.traces), default=0),
        "tokens": run.total_prompt_tokens + run.total_completion_tokens,
        "cost_usd": float(run.estimated_cost_usd),
        "claims_total": len(claim_statuses),
        "claims_rejected_by_voting": claim_statuses.count("rejected_by_voting"),
        "baseline_dense_recall_at_6": recall_at_k(expected_doc_ids, dense_doc_ids),
        "baseline_hybrid_recall_at_6": recall_at_k(expected_doc_ids, hybrid_doc_ids),
        "baseline_dense_mrr": mean_reciprocal_rank(expected_doc_ids, dense_doc_ids),
        "baseline_hybrid_mrr": mean_reciprocal_rank(expected_doc_ids, hybrid_doc_ids),
    }


async def _doc_ids_for_chunks(chunk_ids: Sequence[str]) -> dict[str, str]:
    if not chunk_ids:
        return {}
    rows = DocumentChunk._default_manager.filter(id__in=chunk_ids).values_list(
        "id", "document__doc_id"
    )
    return {str(pk): doc_id async for pk, doc_id in rows}


async def _chunk_contents(chunk_ids: Sequence[str]) -> dict[str, str]:
    if not chunk_ids:
        return {}
    rows = DocumentChunk._default_manager.filter(id__in=chunk_ids).values_list("id", "content")
    return {str(pk): content async for pk, content in rows}


def _mean(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _aggregate(rows: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    claims_total = sum(int(row["claims_total"]) for row in rows)
    rejected = sum(int(row["claims_rejected_by_voting"]) for row in rows)
    return {
        "recall_at_6": _mean([float(row["recall_at_6"]) for row in rows]),
        "mrr": _mean([float(row["mrr"]) for row in rows]),
        "citation_integrity": _mean([float(row["citation_integrity"]) for row in rows]),
        "abstention_accuracy": abstention_accuracy(rows),
        "voting_rejection_rate": rejected / claims_total if claims_total else 0.0,
        "p50_latency_ms": percentile([float(row["latency_ms"]) for row in rows], 50),
        "p95_latency_ms": percentile([float(row["latency_ms"]) for row in rows], 95),
        "mean_rounds": _mean([float(row["rounds"]) for row in rows]),
        "mean_tokens": _mean([float(row["tokens"]) for row in rows]),
        "mean_cost_usd": _mean([float(row["cost_usd"]) for row in rows]),
        "baseline_dense_recall_at_6": _mean(
            [float(row["baseline_dense_recall_at_6"]) for row in rows]
        ),
        "baseline_hybrid_recall_at_6": _mean(
            [float(row["baseline_hybrid_recall_at_6"]) for row in rows]
        ),
        "baseline_dense_mrr": _mean([float(row["baseline_dense_mrr"]) for row in rows]),
        "baseline_hybrid_mrr": _mean([float(row["baseline_hybrid_mrr"]) for row in rows]),
    }


def _write_reports(
    output_dir: Path,
    *,
    case_count: int,
    metrics: Mapping[str, float],
    passed: bool,
    rows: Sequence[Mapping[str, Any]],
) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "report.json"
    markdown_path = output_dir / "report.md"
    json_path.write_text(
        json.dumps(
            {
                "case_count": case_count,
                "passed": passed,
                "metrics": dict(metrics),
                "rows": rows,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    markdown_path.write_text(_render_markdown(case_count, metrics, passed, rows), encoding="utf-8")
    return json_path, markdown_path


def _render_markdown(
    case_count: int,
    metrics: Mapping[str, float],
    passed: bool,
    rows: Sequence[Mapping[str, Any]],
) -> str:
    lines = [
        "# CiteGuard evaluation report",
        "",
        f"- Cases: {case_count}",
        f"- Passed: {passed}",
        "",
        "## Metrics",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        *(f"| {name} | {value:.4f} |" for name, value in metrics.items()),
        "",
        "## Cases",
        "",
        "| Case | Category | Status | Recall@6 | MRR | Integrity | Latency (ms) |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        lines.append(
            f"| {row['id']} | {row['category']} | {row['status']} | "
            f"{float(row['recall_at_6']):.2f} | {float(row['mrr']):.2f} | "
            f"{float(row['citation_integrity']):.2f} | {row['latency_ms']} |"
        )
    return "\n".join(lines) + "\n"
