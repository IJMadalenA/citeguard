"""Strict data-contract tests for the pure core (Phase 1)."""

from datetime import date
from uuid import UUID

import pytest
from pydantic import ValidationError

from citeguard.core.contracts import (
    AttributedClaim,
    AuditedClaim,
    ChunkDraft,
    CitationRef,
    ClaimStatus,
    ClaimVote,
    CoverageLevel,
    DocumentMeta,
    DocumentStatus,
    DraftSynthesis,
    QueryPlan,
    ResearchStatus,
    RetrievalGrade,
    RetrievedChunk,
    SearchFilters,
    SubQuery,
    VerifierBallot,
    VoteVerdict,
)

CHUNK_ID = UUID("00000000-0000-0000-0000-000000000001")


def citation(quote: str = "x" * 15) -> CitationRef:
    return CitationRef(chunk_id=CHUNK_ID, verbatim_quote=quote)


def document_meta(**overrides: object) -> DocumentMeta:
    values = {
        "doc_id": "RFC-001",
        "title": "Title",
        "version": "1.0",
        "status": DocumentStatus.ACTIVE,
        "effective_date": date(2026, 1, 15),
        "category": "security",
        "tags": ["auth"],
    }
    values.update(overrides)
    return DocumentMeta.model_validate(values)


def retrieved_chunk(**overrides: object) -> RetrievedChunk:
    values = {
        "chunk_id": CHUNK_ID,
        "doc_id": "RFC-001",
        "title": "Title",
        "version": "1.0",
        "status": DocumentStatus.ACTIVE,
        "section_path": "RFC-001 > Scope",
        "content": "Content",
        "rrf_score": 0.0,
    }
    values.update(overrides)
    return RetrievedChunk.model_validate(values)


def test_models_are_frozen() -> None:
    filters = SearchFilters()
    with pytest.raises(ValidationError) as exc_info:
        filters.category = "security"  # ty: ignore[invalid-assignment]
    assert exc_info.value.errors()[0]["type"] == "frozen_instance"


def test_models_forbid_extra_fields() -> None:
    with pytest.raises(ValidationError) as exc_info:
        SearchFilters(unknown="value")  # ty: ignore[unknown-argument]
    assert exc_info.value.errors()[0]["type"] == "extra_forbidden"


def test_citation_quote_minimum_length_is_inclusive() -> None:
    assert len(citation("x" * 15).verbatim_quote) == 15
    with pytest.raises(ValidationError):
        citation("x" * 14)


def test_citation_quote_maximum_length_is_inclusive() -> None:
    assert len(citation("x" * 600).verbatim_quote) == 600
    with pytest.raises(ValidationError):
        citation("x" * 601)


def test_attributed_claim_requires_one_to_three_citations() -> None:
    citations = [citation("x" * (15 + index)) for index in range(4)]
    AttributedClaim(
        claim_id="c1", statement="A sufficiently long statement.", citations=[citations[0]]
    )
    AttributedClaim(
        claim_id="c1",
        statement="A sufficiently long statement.",
        citations=citations[:3],
    )
    with pytest.raises(ValidationError):
        AttributedClaim(claim_id="c1", statement="A sufficiently long statement.", citations=[])
    with pytest.raises(ValidationError):
        AttributedClaim(
            claim_id="c1",
            statement="A sufficiently long statement.",
            citations=citations,
        )


def test_query_plan_requires_one_to_four_subqueries() -> None:
    subqueries = [
        SubQuery(subquery_id=f"s{index}", semantic_query="retention policy")
        for index in range(1, 6)
    ]
    QueryPlan(subqueries=subqueries[:1], rationale="x" * 10)
    QueryPlan(subqueries=subqueries[:4], rationale="x" * 10)
    with pytest.raises(ValidationError):
        QueryPlan(subqueries=[], rationale="x" * 10)
    with pytest.raises(ValidationError):
        QueryPlan(subqueries=subqueries, rationale="x" * 10)


def test_query_plan_rejects_duplicate_subquery_ids() -> None:
    first = SubQuery(subquery_id="s1", semantic_query="retention policy")
    duplicate = SubQuery(subquery_id="s1", semantic_query="access control")
    unique = SubQuery(subquery_id="s2", semantic_query="access control")

    with pytest.raises(ValidationError):
        QueryPlan(subqueries=[first, duplicate], rationale="x" * 10)

    plan = QueryPlan(subqueries=[first, unique], rationale="x" * 10)
    assert [item.subquery_id for item in plan.subqueries] == ["s1", "s2"]


def test_draft_synthesis_rejects_duplicate_claim_ids() -> None:
    first = AttributedClaim(
        claim_id="c1",
        statement="A sufficiently long statement.",
        citations=[citation()],
    )
    duplicate = AttributedClaim(
        claim_id="c1",
        statement="Another sufficiently long statement.",
        citations=[citation("y" * 15)],
    )
    unique = AttributedClaim(
        claim_id="c2",
        statement="Another sufficiently long statement.",
        citations=[citation("y" * 15)],
    )

    with pytest.raises(ValidationError):
        DraftSynthesis(claims=[first, duplicate])

    draft = DraftSynthesis(claims=[first, unique])
    assert [claim.claim_id for claim in draft.claims] == ["c1", "c2"]


def test_query_plan_rationale_bounds() -> None:
    subquery = SubQuery(subquery_id="s1", semantic_query="retention policy")
    QueryPlan(subqueries=[subquery], rationale="x" * 10)
    QueryPlan(subqueries=[subquery], rationale="x" * 500)
    with pytest.raises(ValidationError):
        QueryPlan(subqueries=[subquery], rationale="x" * 9)
    with pytest.raises(ValidationError):
        QueryPlan(subqueries=[subquery], rationale="x" * 501)


def test_subquery_identifier_bounds() -> None:
    SubQuery(subquery_id="s1", semantic_query="retention policy")
    SubQuery(subquery_id="s" * 16, semantic_query="retention policy")
    with pytest.raises(ValidationError):
        SubQuery(subquery_id="s", semantic_query="retention policy")
    with pytest.raises(ValidationError):
        SubQuery(subquery_id="s" * 17, semantic_query="retention policy")


def test_subquery_semantic_query_bounds() -> None:
    SubQuery(subquery_id="s1", semantic_query="abcde")
    SubQuery(subquery_id="s1", semantic_query="x" * 400)
    with pytest.raises(ValidationError):
        SubQuery(subquery_id="s1", semantic_query="abcd")
    with pytest.raises(ValidationError):
        SubQuery(subquery_id="s1", semantic_query="x" * 401)


def test_subquery_lexical_keyword_limit() -> None:
    SubQuery(subquery_id="s1", semantic_query="retention policy", lexical_keywords=["k"] * 10)
    with pytest.raises(ValidationError):
        SubQuery(subquery_id="s1", semantic_query="retention policy", lexical_keywords=["k"] * 11)


def test_search_filters_defaults_and_status_validation() -> None:
    filters = SearchFilters()
    assert filters.doc_status is DocumentStatus.ACTIVE
    assert filters.category is None
    assert filters.doc_ids == []
    with pytest.raises(ValidationError):
        SearchFilters(doc_status="retired")


@pytest.mark.parametrize(
    "doc_id",
    ["RFC-001", "POL-002", "SLA-001", "ADR-003", "SEC-002", "GUIDE-001", "GUIDE-999"],
)
def test_document_meta_accepts_all_document_families(doc_id: str) -> None:
    assert document_meta(doc_id=doc_id).doc_id == doc_id


@pytest.mark.parametrize(
    "doc_id",
    ["RFC-01", "RFC-1234", "XRFC-001", "RFC-001a", "SEC-01", "GUIDE-0000", "rfc-001"],
)
def test_document_meta_rejects_malformed_doc_ids(doc_id: str) -> None:
    with pytest.raises(ValidationError):
        document_meta(doc_id=doc_id)


def test_document_meta_rejects_unknown_status() -> None:
    with pytest.raises(ValidationError):
        document_meta(status="retired")


def test_document_meta_parses_effective_date() -> None:
    meta = document_meta(effective_date="2026-03-01")
    assert meta.effective_date == date(2026, 3, 1)
    with pytest.raises(ValidationError):
        document_meta(effective_date="not-a-date")


def test_document_meta_ignores_innocuous_extra_fields() -> None:
    # R7: corpus frontmatter may carry harmless extra keys (owner, reviewers...)
    # without breaking ingestion; they are ignored rather than rejected.
    meta = document_meta(owner="team-x")
    assert meta.doc_id == "RFC-001"
    assert meta.status is DocumentStatus.ACTIVE
    assert "owner" not in meta.model_dump()


def test_chunk_draft_bounds() -> None:
    ChunkDraft(chunk_index=0, section_path="RFC-001", content="Text")
    with pytest.raises(ValidationError):
        ChunkDraft(chunk_index=-1, section_path="RFC-001", content="Text")
    with pytest.raises(ValidationError):
        ChunkDraft(chunk_index=0, section_path="", content="Text")
    with pytest.raises(ValidationError):
        ChunkDraft(chunk_index=0, section_path="RFC-001", content="")


def test_claim_status_includes_pending_voting() -> None:
    assert ClaimStatus.PENDING_VOTING.value == "pending_voting"
    assert ClaimStatus.VERIFIED.value == "verified"
    assert ClaimStatus.REJECTED_UNGROUNDED.value == "rejected_ungrounded"
    assert ClaimStatus.REJECTED_BY_VOTING.value == "rejected_by_voting"
    assert isinstance(ClaimStatus.PENDING_VOTING, str)


def test_invalid_status_values_fail() -> None:
    with pytest.raises(ValueError):
        ClaimStatus("unknown")
    with pytest.raises(ValueError):
        DocumentStatus("unknown")


def test_retrieved_chunk_rejects_negative_rrf_score() -> None:
    assert retrieved_chunk(rrf_score=0.0).rrf_score == 0.0
    with pytest.raises(ValidationError):
        retrieved_chunk(rrf_score=-0.01)


def test_other_core_models_are_usable() -> None:
    vote = ClaimVote(
        claim_id="c1",
        verdict=VoteVerdict.SUPPORTED,
        reason="The evidence supports the claim.",
    )
    ballot = VerifierBallot(votes=[vote])
    assert ballot.votes[0].verdict is VoteVerdict.SUPPORTED

    grade = RetrievalGrade(
        relevant_chunk_ids=[CHUNK_ID],
        coverage=CoverageLevel.PARTIAL,
        missing_information="backup retention",
    )
    assert grade.coverage is CoverageLevel.PARTIAL

    draft = DraftSynthesis(claims=[], unanswered_aspects=["backups"])
    assert draft.claims == []

    audited = AuditedClaim(
        claim_id="c1",
        statement="A sufficiently long statement.",
        status=ClaimStatus.VERIFIED,
        valid_citations=[citation()],
        votes=[("strict_entailment", vote)],
    )
    assert audited.status is ClaimStatus.VERIFIED
    assert audited.votes[0][0] == "strict_entailment"


def test_research_status_enum_values() -> None:
    assert {status.value for status in ResearchStatus} == {
        "answered",
        "partial_answer",
        "insufficient_evidence",
        "budget_exceeded",
        "failed",
    }
