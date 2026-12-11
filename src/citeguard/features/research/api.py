"""HTTP endpoints for research runs and their audit trail."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from ninja import Router
from ninja.errors import HttpError

from citeguard.config.container import get_container
from citeguard.config.security import check_rate_limit, require_api_key
from citeguard.features.research.models import ClaimAudit, ResearchRun, SubQueryTrace
from citeguard.features.research.repository import RunAuditView
from citeguard.features.research.schemas import (
    ClaimOut,
    ResearchDetail,
    ResearchRequest,
    ResearchSummary,
    TraceOut,
)

router = Router(tags=["research"])


def _summary(run: ResearchRun) -> ResearchSummary:
    return ResearchSummary(
        run_id=str(run.id),
        status=run.status,
        verified_claims=run.verified_claims,
        rejected_claims=run.rejected_claims,
        unanswered_aspects=run.unanswered_aspects,
        total_prompt_tokens=run.total_prompt_tokens,
        total_completion_tokens=run.total_completion_tokens,
        estimated_cost_usd=float(run.estimated_cost_usd),
        total_latency_ms=run.total_latency_ms,
    )


def _trace(trace: SubQueryTrace) -> TraceOut:
    return TraceOut(
        id=str(trace.id),
        subquery_id=trace.subquery_id,
        round_number=trace.round_number,
        semantic_query=trace.semantic_query,
        lexical_keywords=trace.lexical_keywords,
        filters=trace.filters,
        retrieved_chunk_ids=trace.retrieved_chunk_ids,
        relevant_chunk_ids=trace.relevant_chunk_ids,
        detected_cross_refs=trace.detected_cross_refs,
        coverage=trace.coverage,
        latency_ms=trace.latency_ms,
    )


def _claim(claim: ClaimAudit) -> ClaimOut:
    return ClaimOut(
        id=str(claim.id),
        claim_id=claim.claim_id,
        statement=claim.statement,
        status=claim.status,
        valid_citations=claim.valid_citations,
        fabricated_citations=claim.fabricated_citations,
        votes=claim.votes,
    )


@router.post("", response=ResearchSummary)
async def submit_research(
    request: HttpRequest, payload: ResearchRequest
) -> ResearchSummary | HttpResponse:
    require_api_key(request)
    limited = check_rate_limit(request, "research", settings.RATE_LIMIT_RESEARCH_PER_MINUTE)
    if limited is not None:
        return limited
    rounds = min(payload.max_retrieval_rounds, settings.MAX_RETRIEVAL_ROUNDS)
    max_cost = (
        None if payload.max_cost_usd is None else min(payload.max_cost_usd, settings.MAX_COST_USD)
    )
    container = get_container()
    orchestrator = await container.orchestrator()
    run = await orchestrator.run(
        payload.question,
        max_rounds=rounds,
        include_deprecated=payload.include_deprecated,
        max_cost_usd=max_cost,
    )
    return _summary(run)


@router.get("/{run_id}", response=ResearchDetail)
async def get_research(request: HttpRequest, run_id: str) -> ResearchDetail:
    require_api_key(request)
    try:
        parsed = uuid.UUID(run_id)
    except ValueError as exc:
        raise HttpError(404, "research run not found") from exc
    view: RunAuditView | None = await get_container().runs.get_run(parsed)
    if view is None:
        raise HttpError(404, "research run not found")
    return ResearchDetail(
        **_summary(view.run).model_dump(),
        question=view.run.question,
        created_at=view.run.created_at,
        traces=[_trace(trace) for trace in view.traces],
        claims=[_claim(claim) for claim in view.claims],
    )
