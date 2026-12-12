"""Async persistence for research audit runs and their traces."""

import uuid
from dataclasses import dataclass
from typing import Any

from citeguard.core.contracts import (
    AuditedClaim,
    CitationRef,
    CoverageLevel,
    ResearchStatus,
)
from citeguard.features.ingestion.models import DocumentChunk
from citeguard.features.research.models import ClaimAudit, ResearchRun, SubQueryTrace


@dataclass
class RunAuditView:
    run: ResearchRun
    traces: list[SubQueryTrace]
    claims: list[ClaimAudit]


def _serialize_citations(citations: list[CitationRef]) -> list[dict[str, Any]]:
    return [citation.model_dump(mode="json") for citation in citations]


class DjangoResearchRepository:
    async def create_run(
        self, question: str, status: ResearchStatus = ResearchStatus.ANSWERED
    ) -> ResearchRun:
        return await ResearchRun._default_manager.acreate(question=question, status=status.value)

    async def update_run(self, run_id: uuid.UUID, **fields: Any) -> None:
        if isinstance(status := fields.get("status"), ResearchStatus):
            fields["status"] = status.value
        await ResearchRun._default_manager.filter(pk=run_id).aupdate(**fields)

    async def add_subquery_trace(
        self,
        run_id: uuid.UUID,
        *,
        subquery_id: str,
        round_number: int,
        semantic_query: str,
        lexical_keywords: list[str],
        filters: dict[str, Any],
        retrieved_chunk_ids: list[str],
        relevant_chunk_ids: list[str],
        detected_cross_refs: list[str],
        coverage: CoverageLevel,
        latency_ms: int,
    ) -> SubQueryTrace:
        return await SubQueryTrace._default_manager.acreate(
            run_id=run_id,
            subquery_id=subquery_id,
            round_number=round_number,
            semantic_query=semantic_query,
            lexical_keywords=lexical_keywords,
            filters=filters,
            retrieved_chunk_ids=retrieved_chunk_ids,
            relevant_chunk_ids=relevant_chunk_ids,
            detected_cross_refs=detected_cross_refs,
            coverage=coverage.value,
            latency_ms=latency_ms,
        )

    async def add_claim_audits(
        self, run_id: uuid.UUID, claims: list[AuditedClaim]
    ) -> list[ClaimAudit]:
        return await ClaimAudit._default_manager.abulk_create(
            [
                ClaimAudit(
                    run_id=run_id,
                    claim_id=claim.claim_id,
                    statement=claim.statement,
                    status=claim.status.value,
                    valid_citations=_serialize_citations(claim.valid_citations),
                    fabricated_citations=_serialize_citations(claim.fabricated_citations),
                    votes=[[role, vote.model_dump(mode="json")] for role, vote in claim.votes],
                )
                for claim in claims
            ]
        )

    async def get_run(self, run_id: uuid.UUID) -> RunAuditView | None:
        run = await ResearchRun._default_manager.filter(pk=run_id).afirst()
        if run is None:
            return None
        traces = [
            trace
            async for trace in SubQueryTrace._default_manager.filter(run_id=run_id).order_by(
                "round_number", "id"
            )
        ]
        claims = [
            claim
            async for claim in ClaimAudit._default_manager.filter(run_id=run_id).order_by("id")
        ]
        return RunAuditView(run=run, traces=traces, claims=claims)

    async def list_runs(
        self,
        *,
        status: str | None = None,
        query: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[ResearchRun], int]:
        queryset = ResearchRun._default_manager.all()
        if status:
            queryset = queryset.filter(status=status)
        if query:
            queryset = queryset.filter(question__icontains=query)
        total = await queryset.acount()
        items = [run async for run in queryset.order_by("-created_at")[offset : offset + limit]]
        return items, total

    async def get_chunks_by_ids(self, chunk_ids: list[str]) -> list[DocumentChunk]:
        if not chunk_ids:
            return []
        return [
            chunk
            async for chunk in DocumentChunk._default_manager.filter(
                pk__in=chunk_ids
            ).select_related("document")
        ]
