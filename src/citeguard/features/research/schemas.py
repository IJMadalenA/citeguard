"""Request and response schemas for the research API."""

from datetime import datetime
from typing import Any

from ninja import Schema
from pydantic import Field


class ResearchRequest(Schema):
    question: str = Field(min_length=5, max_length=2000)
    max_retrieval_rounds: int = Field(default=2, ge=1)
    include_deprecated: bool = False
    max_cost_usd: float | None = Field(default=None, ge=0)


class ResearchSummary(Schema):
    run_id: str
    status: str
    verified_claims: list[dict[str, Any]]
    rejected_claims: list[dict[str, Any]]
    unanswered_aspects: list[str]
    total_prompt_tokens: int
    total_completion_tokens: int
    estimated_cost_usd: float
    total_latency_ms: int


class RunListItem(Schema):
    run_id: str
    question: str
    status: str
    verified_count: int
    rejected_count: int
    total_tokens: int
    estimated_cost_usd: float
    total_latency_ms: int
    created_at: datetime


class ResearchList(Schema):
    items: list[RunListItem]
    total: int
    limit: int
    offset: int


class EvidenceOut(Schema):
    chunk_id: str
    doc_id: str
    title: str
    version: str
    status: str
    section_path: str
    content: str


class TraceOut(Schema):
    id: str
    subquery_id: str
    round_number: int
    semantic_query: str
    lexical_keywords: list[str]
    filters: dict[str, Any]
    retrieved_chunk_ids: list[str]
    relevant_chunk_ids: list[str]
    detected_cross_refs: list[str]
    coverage: str
    latency_ms: int


class ClaimOut(Schema):
    id: str
    claim_id: str
    statement: str
    status: str
    valid_citations: list[dict[str, Any]]
    fabricated_citations: list[dict[str, Any]]
    votes: list[list[Any]]


class ResearchDetail(ResearchSummary):
    question: str
    created_at: datetime
    traces: list[TraceOut]
    claims: list[ClaimOut]
    evidence: list[EvidenceOut]
