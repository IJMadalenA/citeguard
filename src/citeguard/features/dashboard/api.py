"""Dashboard aggregate endpoints: stats and latest evaluation report."""

from __future__ import annotations

import json
import math
from typing import Any

from asgiref.sync import sync_to_async
from django.conf import settings
from django.http import HttpRequest
from ninja import Router
from ninja.errors import HttpError

from citeguard.config.security import require_api_key
from citeguard.features.dashboard.schemas import StatsOut, StatusCount
from citeguard.features.ingestion.models import Document, DocumentChunk
from citeguard.features.research.models import ResearchRun

router = Router(tags=["dashboard"])

_STATUS_ORDER = [
    "answered",
    "partial_answer",
    "insufficient_evidence",
    "budget_exceeded",
    "failed",
]


def _percentile(values: list[int], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile / 100
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(ordered[lower])
    return ordered[lower] * (upper - position) + ordered[upper] * (position - lower)


def _eval_report() -> dict[str, Any] | None:
    path = settings.EVAL_REPORT_PATH
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _stats() -> StatsOut:
    runs = list(ResearchRun._default_manager.all())
    latencies = [run.total_latency_ms for run in runs]
    counts: dict[str, int] = {status: 0 for status in _STATUS_ORDER}
    for run in runs:
        counts[run.status] = counts.get(run.status, 0) + 1
    report = _eval_report()
    metrics = report.get("metrics") if report else None
    return StatsOut(
        total_runs=len(runs),
        runs_by_status=[
            StatusCount(status=status, count=count) for status, count in counts.items()
        ],
        total_documents=Document._default_manager.count(),
        total_chunks=DocumentChunk._default_manager.count(),
        verified_claims=sum(len(run.verified_claims) for run in runs),
        rejected_claims=sum(len(run.rejected_claims) for run in runs),
        avg_latency_ms=sum(latencies) / len(latencies) if latencies else 0.0,
        p50_latency_ms=_percentile(latencies, 50),
        p95_latency_ms=_percentile(latencies, 95),
        total_tokens=sum(run.total_prompt_tokens + run.total_completion_tokens for run in runs),
        total_cost_usd=sum(float(run.estimated_cost_usd) for run in runs),
        eval_metrics=metrics if isinstance(metrics, dict) else None,
    )


def _latest_eval() -> dict[str, Any]:
    report = _eval_report()
    if report is None:
        raise HttpError(404, "evaluation report not found")
    return report


@router.get("/stats", response=StatsOut)
async def stats(request: HttpRequest) -> StatsOut:
    require_api_key(request)
    return await sync_to_async(_stats)()


@router.get("/evals/latest", response=dict[str, Any])
async def latest_eval(request: HttpRequest) -> dict[str, Any]:
    require_api_key(request)
    return await sync_to_async(_latest_eval)()
