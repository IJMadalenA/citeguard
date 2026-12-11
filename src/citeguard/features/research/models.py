"""Audit tables for research runs, subquery traces and claim verdicts."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from django.db import models


class ResearchRun(models.Model):
    id: uuid.UUID = models.UUIDField(  # ty: ignore[invalid-assignment]
        primary_key=True, default=uuid.uuid4, editable=False
    )
    question: str = models.TextField()  # ty: ignore[invalid-assignment]
    status: str = models.CharField(max_length=32)  # ty: ignore[invalid-assignment]
    verified_claims: list[dict[str, Any]] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    rejected_claims: list[dict[str, Any]] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    unanswered_aspects: list[str] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    evidence_chunk_ids: list[str] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    total_prompt_tokens: int = models.PositiveIntegerField(default=0)  # ty: ignore[invalid-assignment]
    total_completion_tokens: int = models.PositiveIntegerField(default=0)  # ty: ignore[invalid-assignment]
    estimated_cost_usd: Decimal = models.DecimalField(  # ty: ignore[invalid-assignment]
        max_digits=12, decimal_places=6, default=0
    )
    total_latency_ms: int = models.PositiveIntegerField(default=0)  # ty: ignore[invalid-assignment]
    created_at: datetime = models.DateTimeField(auto_now_add=True)  # ty: ignore[invalid-assignment]

    if TYPE_CHECKING:
        objects: Any

    class Meta:
        indexes = [  # noqa: RUF012 - Django model API uses mutable class attributes
            models.Index(fields=["created_at"], name="research_run_created_idx")
        ]


class SubQueryTrace(models.Model):
    id: uuid.UUID = models.UUIDField(  # ty: ignore[invalid-assignment]
        primary_key=True, default=uuid.uuid4, editable=False
    )
    run: ResearchRun = models.ForeignKey(  # ty: ignore[invalid-assignment]
        ResearchRun, on_delete=models.CASCADE, related_name="traces"
    )
    run_id: uuid.UUID
    subquery_id: str = models.CharField(max_length=64)  # ty: ignore[invalid-assignment]
    round_number: int = models.PositiveIntegerField()  # ty: ignore[invalid-assignment]
    semantic_query: str = models.TextField()  # ty: ignore[invalid-assignment]
    lexical_keywords: list[str] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    filters: dict[str, Any] = models.JSONField(default=dict)  # ty: ignore[invalid-assignment]
    retrieved_chunk_ids: list[str] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    relevant_chunk_ids: list[str] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    detected_cross_refs: list[str] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    coverage: str = models.CharField(max_length=32)  # ty: ignore[invalid-assignment]
    latency_ms: int = models.PositiveIntegerField()  # ty: ignore[invalid-assignment]

    if TYPE_CHECKING:
        objects: Any

    class Meta:
        indexes = [  # noqa: RUF012 - Django model API uses mutable class attributes
            models.Index(
                fields=["run", "subquery_id", "round_number"],
                name="research_trace_run_sq_round",
            )
        ]


class ClaimAudit(models.Model):
    id: uuid.UUID = models.UUIDField(  # ty: ignore[invalid-assignment]
        primary_key=True, default=uuid.uuid4, editable=False
    )
    run: ResearchRun = models.ForeignKey(  # ty: ignore[invalid-assignment]
        ResearchRun, on_delete=models.CASCADE, related_name="claims"
    )
    run_id: uuid.UUID
    claim_id: str = models.CharField(max_length=64)  # ty: ignore[invalid-assignment]
    statement: str = models.TextField()  # ty: ignore[invalid-assignment]
    status: str = models.CharField(max_length=32)  # ty: ignore[invalid-assignment]
    valid_citations: list[dict[str, Any]] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    fabricated_citations: list[dict[str, Any]] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]
    votes: list[list[Any]] = models.JSONField(default=list)  # ty: ignore[invalid-assignment]

    if TYPE_CHECKING:
        objects: Any

    class Meta:
        indexes = [  # noqa: RUF012 - Django model API uses mutable class attributes
            models.Index(fields=["run", "claim_id"], name="research_claim_run_claim_idx")
        ]
