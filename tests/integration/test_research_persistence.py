"""Persistence tests for research audit models and repository (Phase 3, Task 8)."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from citeguard.core.contracts import (
    AuditedClaim,
    CitationRef,
    ClaimStatus,
    ClaimVote,
    CoverageLevel,
    ResearchStatus,
    VoteVerdict,
)

# isort: split
from citeguard.features.research.models import ClaimAudit, ResearchRun, SubQueryTrace
from citeguard.features.research.repository import DjangoResearchRepository, RunAuditView

pytestmark = pytest.mark.django_db(transaction=True)

QUESTION = "How long are audit logs retained for security incidents?"


def _citation(chunk_id: uuid.UUID, quote: str) -> CitationRef:
    return CitationRef(chunk_id=chunk_id, verbatim_quote=quote)


async def test_create_and_update_run_round_trips_totals_and_json_fields():
    repo = DjangoResearchRepository()
    run = await repo.create_run(QUESTION, status=ResearchStatus.ANSWERED)

    assert isinstance(run, ResearchRun)
    assert isinstance(run.id, uuid.UUID)
    assert run.question == QUESTION
    assert run.status == ResearchStatus.ANSWERED.value
    assert run.created_at is not None

    evidence_chunk_ids = [str(uuid.uuid4()), str(uuid.uuid4())]
    verified_claims = [
        {
            "claim_id": "claim-1",
            "statement": "Audit logs are retained for 365 days.",
            "citations": [str(uuid.uuid4())],
        }
    ]
    rejected_claims = [{"claim_id": "claim-2", "reason": "contradicted by policy"}]

    await repo.update_run(
        run.id,
        total_prompt_tokens=1234,
        total_completion_tokens=567,
        estimated_cost_usd=Decimal("0.012345"),
        total_latency_ms=2500,
        status=ResearchStatus.PARTIAL_ANSWER,
        verified_claims=verified_claims,
        rejected_claims=rejected_claims,
        unanswered_aspects=["jurisdiction-specific exceptions"],
        evidence_chunk_ids=evidence_chunk_ids,
    )

    view = await repo.get_run(run.id)

    assert isinstance(view, RunAuditView)
    assert view is not None
    stored = view.run
    assert stored.id == run.id
    assert stored.question == QUESTION
    assert stored.status == ResearchStatus.PARTIAL_ANSWER.value
    assert stored.total_prompt_tokens == 1234
    assert stored.total_completion_tokens == 567
    assert Decimal(str(stored.estimated_cost_usd)) == Decimal("0.012345")
    assert stored.total_latency_ms == 2500
    assert stored.verified_claims == verified_claims
    assert stored.rejected_claims == rejected_claims
    assert stored.unanswered_aspects == ["jurisdiction-specific exceptions"]
    assert stored.evidence_chunk_ids == evidence_chunk_ids
    assert view.traces == []
    assert view.claims == []


async def test_two_subquery_traces_round_trip_json_coverage_and_cross_refs():
    repo = DjangoResearchRepository()
    run = await repo.create_run(QUESTION)

    first = await repo.add_subquery_trace(
        run.id,
        subquery_id="sq-retention",
        round_number=1,
        semantic_query="audit log retention period",
        lexical_keywords=["audit", "retention"],
        filters={"doc_status": "active", "category": "security", "doc_ids": []},
        retrieved_chunk_ids=["chunk-a", "chunk-b"],
        relevant_chunk_ids=["chunk-a"],
        detected_cross_refs=["RFC-004"],
        coverage=CoverageLevel.PARTIAL,
        latency_ms=42,
    )
    second = await repo.add_subquery_trace(
        run.id,
        subquery_id="sq-exceptions",
        round_number=2,
        semantic_query="legal exceptions to audit log retention",
        lexical_keywords=["legal", "exception"],
        filters={"doc_status": "active", "category": "legal", "doc_ids": ["POL-001"]},
        retrieved_chunk_ids=["chunk-c"],
        relevant_chunk_ids=["chunk-c", "chunk-d"],
        detected_cross_refs=["POL-001", "SEC-002"],
        coverage=CoverageLevel.SUFFICIENT,
        latency_ms=17,
    )

    assert isinstance(first, SubQueryTrace)
    assert isinstance(second, SubQueryTrace)
    assert first.run_id == run.id
    assert second.run_id == run.id

    view = await repo.get_run(run.id)
    assert view is not None
    traces = {trace.subquery_id: trace for trace in view.traces}
    assert set(traces) == {"sq-retention", "sq-exceptions"}

    retention = traces["sq-retention"]
    assert retention.round_number == 1
    assert retention.semantic_query == "audit log retention period"
    assert retention.lexical_keywords == ["audit", "retention"]
    assert retention.filters == {
        "doc_status": "active",
        "category": "security",
        "doc_ids": [],
    }
    assert retention.retrieved_chunk_ids == ["chunk-a", "chunk-b"]
    assert retention.relevant_chunk_ids == ["chunk-a"]
    assert retention.detected_cross_refs == ["RFC-004"]
    assert retention.coverage == CoverageLevel.PARTIAL.value
    assert retention.latency_ms == 42

    exceptions = traces["sq-exceptions"]
    assert exceptions.round_number == 2
    assert exceptions.semantic_query == "legal exceptions to audit log retention"
    assert exceptions.lexical_keywords == ["legal", "exception"]
    assert exceptions.filters == {
        "doc_status": "active",
        "category": "legal",
        "doc_ids": ["POL-001"],
    }
    assert exceptions.retrieved_chunk_ids == ["chunk-c"]
    assert exceptions.relevant_chunk_ids == ["chunk-c", "chunk-d"]
    assert exceptions.detected_cross_refs == ["POL-001", "SEC-002"]
    assert exceptions.coverage == CoverageLevel.SUFFICIENT.value
    assert exceptions.latency_ms == 17


async def test_three_claim_audits_round_trip_statuses_citations_and_votes():
    repo = DjangoResearchRepository()
    run = await repo.create_run(QUESTION)

    valid_quote = "Audit logs are retained for 365 days."
    valid_chunk_id = uuid.uuid4()
    fabricated_quote = "Audit logs are retained forever without exception."
    fabricated_chunk_id = uuid.uuid4()
    votes = [
        (
            "panel-a",
            ClaimVote(
                claim_id="claim-2",
                verdict=VoteVerdict.UNSUPPORTED,
                reason="no passage supports the claim",
            ),
        ),
        (
            "panel-b",
            ClaimVote(
                claim_id="claim-2",
                verdict=VoteVerdict.CONTRADICTED,
                reason="policy states a finite retention period",
            ),
        ),
        (
            "panel-c",
            ClaimVote(
                claim_id="claim-2",
                verdict=VoteVerdict.CONTRADICTED,
                reason="retention is capped at 365 days",
            ),
        ),
    ]
    audited_claims = [
        AuditedClaim(
            claim_id="claim-1",
            statement="Audit logs are retained for 365 days.",
            status=ClaimStatus.VERIFIED,
            valid_citations=[_citation(valid_chunk_id, valid_quote)],
        ),
        AuditedClaim(
            claim_id="claim-2",
            statement="Audit logs are retained forever.",
            status=ClaimStatus.REJECTED_BY_VOTING,
            votes=votes,
        ),
        AuditedClaim(
            claim_id="claim-3",
            statement="Audit logs have no retention limit.",
            status=ClaimStatus.REJECTED_UNGROUNDED,
            fabricated_citations=[_citation(fabricated_chunk_id, fabricated_quote)],
        ),
    ]

    stored = await repo.add_claim_audits(run.id, audited_claims)

    assert len(stored) == 3
    assert all(isinstance(claim, ClaimAudit) for claim in stored)
    assert {claim.claim_id for claim in stored} == {"claim-1", "claim-2", "claim-3"}
    assert all(claim.run_id == run.id for claim in stored)

    view = await repo.get_run(run.id)
    assert view is not None
    claims = {claim.claim_id: claim for claim in view.claims}
    assert set(claims) == {"claim-1", "claim-2", "claim-3"}

    verified = claims["claim-1"]
    assert verified.status == ClaimStatus.VERIFIED.value
    assert verified.valid_citations == [
        {"chunk_id": str(valid_chunk_id), "verbatim_quote": valid_quote}
    ]
    assert verified.fabricated_citations == []
    assert verified.votes == []

    voting = claims["claim-2"]
    assert voting.status == ClaimStatus.REJECTED_BY_VOTING.value
    assert voting.valid_citations == []
    assert voting.fabricated_citations == []
    assert voting.votes == [
        [
            "panel-a",
            {
                "claim_id": "claim-2",
                "verdict": VoteVerdict.UNSUPPORTED.value,
                "reason": "no passage supports the claim",
            },
        ],
        [
            "panel-b",
            {
                "claim_id": "claim-2",
                "verdict": VoteVerdict.CONTRADICTED.value,
                "reason": "policy states a finite retention period",
            },
        ],
        [
            "panel-c",
            {
                "claim_id": "claim-2",
                "verdict": VoteVerdict.CONTRADICTED.value,
                "reason": "retention is capped at 365 days",
            },
        ],
    ]

    ungrounded = claims["claim-3"]
    assert ungrounded.status == ClaimStatus.REJECTED_UNGROUNDED.value
    assert ungrounded.valid_citations == []
    assert ungrounded.fabricated_citations == [
        {"chunk_id": str(fabricated_chunk_id), "verbatim_quote": fabricated_quote}
    ]
    assert ungrounded.votes == []


async def test_get_run_returns_none_for_unknown_id():
    repo = DjangoResearchRepository()

    assert await repo.get_run(uuid.uuid4()) is None


async def test_deleting_run_cascades_traces_and_claim_audits():
    repo = DjangoResearchRepository()
    run = await repo.create_run(QUESTION)
    await repo.add_subquery_trace(
        run.id,
        subquery_id="sq-cascade",
        round_number=1,
        semantic_query="cascade deletion probe",
        lexical_keywords=["cascade"],
        filters={},
        retrieved_chunk_ids=["chunk-x"],
        relevant_chunk_ids=["chunk-x"],
        detected_cross_refs=[],
        coverage=CoverageLevel.INSUFFICIENT,
        latency_ms=5,
    )
    await repo.add_claim_audits(
        run.id,
        [
            AuditedClaim(
                claim_id="claim-cascade",
                statement="Cascade deletion removes audit rows.",
                status=ClaimStatus.REJECTED_UNGROUNDED,
                fabricated_citations=[
                    _citation(uuid.uuid4(), "This quote is fabricated for cascade.")
                ],
            )
        ],
    )

    await ResearchRun.objects.filter(pk=run.id).adelete()  # ty: ignore[missing-attribute, unused-ignore-comment]

    assert (  # ty: ignore[missing-attribute, unused-ignore-comment]
        await SubQueryTrace.objects.filter(run_id=run.id).acount() == 0
    )
    assert (  # ty: ignore[missing-attribute, unused-ignore-comment]
        await ClaimAudit.objects.filter(run_id=run.id).acount() == 0
    )
