"""Immutable data contracts for the pure core."""

from datetime import date
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DocumentStatus(StrEnum):
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    DRAFT = "draft"


class CoverageLevel(StrEnum):
    SUFFICIENT = "sufficient"
    PARTIAL = "partial"
    INSUFFICIENT = "insufficient"


class VoteVerdict(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTED = "contradicted"


class ClaimStatus(StrEnum):
    PENDING_VOTING = "pending_voting"
    VERIFIED = "verified"
    REJECTED_UNGROUNDED = "rejected_ungrounded"
    REJECTED_BY_VOTING = "rejected_by_voting"


class ResearchStatus(StrEnum):
    ANSWERED = "answered"
    PARTIAL_ANSWER = "partial_answer"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    BUDGET_EXCEEDED = "budget_exceeded"
    FAILED = "failed"


class SearchFilters(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    doc_status: DocumentStatus | None = DocumentStatus.ACTIVE
    category: str | None = None
    doc_ids: list[str] = Field(default_factory=list)


class SubQuery(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    subquery_id: str = Field(min_length=2, max_length=16)
    semantic_query: str = Field(min_length=5, max_length=400)
    lexical_keywords: list[str] = Field(default_factory=list, max_length=10)
    filters: SearchFilters = Field(default_factory=SearchFilters)


class QueryPlan(BaseModel):
    """Structured output of the Planner (Sectioning)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    subqueries: list[SubQuery] = Field(min_length=1, max_length=4)
    rationale: str = Field(min_length=10, max_length=500)

    @model_validator(mode="after")
    def _unique_subquery_ids(self) -> "QueryPlan":
        ids = [subquery.subquery_id for subquery in self.subqueries]
        if len(ids) != len(set(ids)):
            raise ValueError("subquery_id values must be unique")
        return self


class RetrievedChunk(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_id: UUID
    doc_id: str
    title: str
    version: str
    status: DocumentStatus
    section_path: str
    content: str
    dense_rank: int | None = None
    lexical_rank: int | None = None
    rrf_score: float = Field(ge=0.0)


class RetrievalGrade(BaseModel):
    """Structured output of the Grader per Agentic RAG round."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    relevant_chunk_ids: list[UUID] = Field(default_factory=list)
    coverage: CoverageLevel
    missing_information: str = Field(default="", max_length=400)
    refined_semantic_query: str | None = None
    refined_lexical_keywords: list[str] = Field(default_factory=list, max_length=10)
    follow_doc_ids: list[str] = Field(default_factory=list, max_length=3)


class CitationRef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_id: UUID
    verbatim_quote: str = Field(min_length=15, max_length=600)


class AttributedClaim(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str = Field(min_length=2, max_length=16)
    statement: str = Field(min_length=10, max_length=1000)
    citations: list[CitationRef] = Field(min_length=1, max_length=3)


class DraftSynthesis(BaseModel):
    """Structured output of the Synthesizer."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    claims: list[AttributedClaim] = Field(default_factory=list, max_length=15)
    unanswered_aspects: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def _unique_claim_ids(self) -> "DraftSynthesis":
        ids = [claim.claim_id for claim in self.claims]
        if len(ids) != len(set(ids)):
            raise ValueError("claim_id values must be unique")
        return self


class ClaimVote(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str
    verdict: VoteVerdict
    reason: str = Field(min_length=5, max_length=400)


class VerifierBallot(BaseModel):
    """Structured output of each Voting panel member."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    votes: list[ClaimVote]


class AuditedClaim(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str
    statement: str
    status: ClaimStatus
    valid_citations: list[CitationRef] = Field(default_factory=list)
    fabricated_citations: list[CitationRef] = Field(default_factory=list)
    votes: list[tuple[str, ClaimVote]] = Field(default_factory=list)


class DocumentMeta(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore")

    doc_id: str = Field(pattern=r"^(?:RFC|POL|SLA|ADR|SEC|GUIDE)-\d{3}$")
    title: str = Field(min_length=1, max_length=255)
    version: str = Field(min_length=1, max_length=32)
    status: DocumentStatus
    effective_date: date | None = None
    category: str = Field(min_length=1, max_length=64)
    tags: list[str] = Field(default_factory=list)


class ChunkDraft(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_index: int = Field(ge=0)
    section_path: str = Field(min_length=1, max_length=512)
    content: str = Field(min_length=1)
