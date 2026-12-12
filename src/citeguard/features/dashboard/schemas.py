"""Response schemas for dashboard aggregate endpoints."""

from ninja import Schema


class StatusCount(Schema):
    status: str
    count: int


class StatsOut(Schema):
    total_runs: int
    runs_by_status: list[StatusCount]
    total_documents: int
    total_chunks: int
    verified_claims: int
    rejected_claims: int
    avg_latency_ms: float
    p50_latency_ms: float
    p95_latency_ms: float
    total_tokens: int
    total_cost_usd: float
    eval_metrics: dict[str, float] | None = None
