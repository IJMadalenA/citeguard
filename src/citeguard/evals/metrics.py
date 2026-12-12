"""Evaluation metrics for the deterministic benchmark (Phase 5)."""

from collections.abc import Mapping, Sequence
from typing import Any


def _normalize(text: str) -> str:
    return " ".join(text.split())


def recall_at_k(
    expected_doc_ids: Sequence[str], retrieved_doc_ids: Sequence[str], k: int = 6
) -> float:
    """Fraction of expected documents present in the retrieved top-k."""
    expected = set(expected_doc_ids)
    if not expected:
        return 1.0
    retrieved = set(retrieved_doc_ids[:k])
    return sum(1 for doc_id in expected if doc_id in retrieved) / len(expected)


def mean_reciprocal_rank(
    expected_doc_ids: Sequence[str], retrieved_doc_ids: Sequence[str]
) -> float:
    """Reciprocal rank of the first retrieved document that was expected."""
    expected = set(expected_doc_ids)
    if not expected:
        return 0.0
    for rank, doc_id in enumerate(retrieved_doc_ids, start=1):
        if doc_id in expected:
            return 1.0 / rank
    return 0.0


def citation_integrity(
    citations: Sequence[Mapping[str, Any]], chunk_contents: Mapping[str, str]
) -> float:
    """Fraction of citations whose quote appears verbatim in the cited chunk."""
    if not citations:
        return 1.0
    valid = 0
    for citation in citations:
        quote = _normalize(str(citation.get("verbatim_quote", "")))
        content = chunk_contents.get(str(citation.get("chunk_id", "")))
        if quote and content is not None and quote in _normalize(content):
            valid += 1
    return valid / len(citations)


def abstention_accuracy(rows: Sequence[Mapping[str, Any]]) -> float:
    """Fraction of abstention cases that abstained as expected."""
    traps = [row for row in rows if row.get("expected_status") == "insufficient_evidence"]
    if not traps:
        return 1.0
    correct = sum(1 for row in traps if row.get("status") == row.get("expected_status"))
    return correct / len(traps)


def voting_rejection_rate(claims: Sequence[Mapping[str, Any]]) -> float:
    """Fraction of audited claims rejected by the voting panel."""
    if not claims:
        return 0.0
    rejected = sum(1 for claim in claims if claim.get("status") == "rejected_by_voting")
    return rejected / len(claims)


def percentile(values: Sequence[float], p: float) -> float:
    """Linear-interpolated percentile (same convention as numpy's default)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    position = (len(ordered) - 1) * p / 100.0
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return float(ordered[lower] + (ordered[upper] - ordered[lower]) * fraction)
