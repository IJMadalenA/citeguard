"""Typer CLI: ingest, search, ask and eval commands."""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from pathlib import Path
from typing import Any

import typer

from citeguard.config.container import Container
from citeguard.config.env import Settings
from citeguard.core.contracts import ResearchStatus, SubQuery
from citeguard.evals.runner import EvalReport, run_dataset
from citeguard.features.ingestion.models import DocumentChunk

app = typer.Typer(help="Motor de investigación documental con citas verificables.")

_FAILED_STATUSES = frozenset(
    {
        ResearchStatus.INSUFFICIENT_EVIDENCE.value,
        ResearchStatus.BUDGET_EXCEEDED.value,
        ResearchStatus.FAILED.value,
    }
)


def _build_container(provider: str | None) -> Container:
    return Container(Settings(llm_provider=provider) if provider else Settings())


def _run(operation: Coroutine[Any, Any, None]) -> None:
    try:
        asyncio.run(operation)
    except typer.Exit:
        raise
    except Exception as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None


@app.command()
def ingest(
    path: Path = typer.Argument(Path("corpus")),  # noqa: B008
    provider: str | None = typer.Option(None, "--provider"),
) -> None:
    """Ingest every Markdown document under PATH idempotently."""
    _run(_ingest(path, provider))


async def _ingest(path: Path, provider: str | None) -> None:
    container = _build_container(provider)
    try:
        report = await container.ingestion.ingest_path(path)
    finally:
        await container.aclose()
    typer.echo(
        f"documents_seen={report.documents_seen} created={report.created} "
        f"updated={report.updated} skipped={report.skipped} "
        f"chunks_written={report.chunks_written}"
    )


@app.command()
def search(query: str) -> None:
    """Run one hybrid dense + lexical search against the ingested corpus."""
    _run(_search(query))


async def _search(query: str) -> None:
    container = _build_container(None)
    try:
        store = await container.search()
        embedding = (await container.embeddings.embed([query]))[0]
        subquery = SubQuery(subquery_id="s1", semantic_query=query, lexical_keywords=[query])
        for chunk in await store.search(subquery, embedding):
            typer.echo(f"{chunk.doc_id} {chunk.version} {chunk.section_path} {chunk.rrf_score:.6f}")
    finally:
        await container.aclose()


@app.command()
def ask(
    question: str,
    provider: str | None = typer.Option(None, "--provider"),
    max_rounds: int = typer.Option(2, "--max-rounds"),
    include_deprecated: bool = typer.Option(False, "--include-deprecated"),
    max_cost: float | None = typer.Option(None, "--max-cost"),
    show_audit: bool = typer.Option(False, "--show-audit"),
) -> None:
    """Research a question and print the verified answer with its sources."""
    _run(
        _ask(
            question,
            provider=provider,
            max_rounds=max_rounds,
            include_deprecated=include_deprecated,
            max_cost=max_cost,
            show_audit=show_audit,
        )
    )


async def _ask(
    question: str,
    *,
    provider: str | None,
    max_rounds: int,
    include_deprecated: bool,
    max_cost: float | None,
    show_audit: bool,
) -> None:
    container = _build_container(provider)
    try:
        orchestrator = await container.orchestrator()
        run = await orchestrator.run(
            question,
            max_rounds=max_rounds,
            include_deprecated=include_deprecated,
            max_cost_usd=max_cost,
        )
        typer.echo(f"status: {run.status}")
        for claim in run.verified_claims:
            typer.echo(f"claim: {claim['statement']}")
        for doc_id, version, section_path in await _evidence_sources(run.evidence_chunk_ids):
            typer.echo(f"source: {doc_id} {version} {section_path}")
        if show_audit:
            await _print_audit(container, run.id)
        if run.status in _FAILED_STATUSES:
            raise typer.Exit(1)
    finally:
        await container.aclose()


async def _evidence_sources(chunk_ids: list[str]) -> list[tuple[str, str, str]]:
    if not chunk_ids:
        return []
    rows = [
        row
        async for row in DocumentChunk._default_manager.select_related("document").filter(
            id__in=chunk_ids
        )
    ]
    return [(row.document.doc_id, row.document.version, row.section_path) for row in rows]


async def _print_audit(container: Container, run_id: Any) -> None:
    view = await container.runs.get_run(run_id)
    if view is None:
        return
    for trace in view.traces:
        typer.echo(
            f"trace: {trace.subquery_id} round={trace.round_number} "
            f"coverage={trace.coverage} query={trace.semantic_query}"
        )
    for claim in view.claims:
        typer.echo(f"audit: {claim.claim_id} status={claim.status} statement={claim.statement}")


@app.command("eval")
def eval_command(
    dataset: Path = typer.Option(  # noqa: B008
        Path("evals/dataset/benchmark_questions.json"), "--dataset"
    ),
    provider: str | None = typer.Option(None, "--provider"),
    output_dir: Path = typer.Option(Path("evals/reports"), "--output-dir"),  # noqa: B008
    limit: int | None = typer.Option(None, "--limit"),
) -> None:
    """Run the evaluation benchmark and write JSON/Markdown reports."""
    try:
        report = asyncio.run(
            run_dataset(
                dataset,
                output_dir=output_dir,
                provider=provider or "fake",
                limit=limit,
            )
        )
    except typer.Exit:
        raise
    except Exception as exc:
        typer.echo(f"error: {exc}", err=True)
        raise typer.Exit(1) from None
    _print_eval_report(report)
    if not report.passed:
        raise typer.Exit(1)


def _print_eval_report(report: EvalReport) -> None:
    metrics = report.metrics
    typer.echo(
        f"cases={report.case_count} passed={report.passed} "
        f"recall_at_6={metrics['recall_at_6']:.3f} mrr={metrics['mrr']:.3f} "
        f"citation_integrity={metrics['citation_integrity']:.3f} "
        f"abstention={metrics['abstention_accuracy']:.3f} "
        f"voting_rejection={metrics['voting_rejection_rate']:.3f}"
    )
    typer.echo(
        f"latency_ms p50={metrics['p50_latency_ms']:.1f} p95={metrics['p95_latency_ms']:.1f} "
        f"rounds={metrics['mean_rounds']:.2f} tokens={metrics['mean_tokens']:.2f} "
        f"cost_usd={metrics['mean_cost_usd']:.4f}"
    )
    typer.echo(f"report_json={report.json_path}")
    typer.echo(f"report_md={report.markdown_path}")
