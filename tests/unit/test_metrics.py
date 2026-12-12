"""Evaluation metrics unit tests (Phase 5, Task 10)."""

import pytest
from citeguard.evals.metrics import (
    abstention_accuracy,
    citation_integrity,
    mean_reciprocal_rank,
    percentile,
    recall_at_k,
    voting_rejection_rate,
)


def test_recall_at_k_counts_expected_docs_in_top_k():
    expected = ["RFC-001", "RFC-002"]
    retrieved = ["RFC-009", "RFC-001", "RFC-002"]
    assert recall_at_k(expected, retrieved, k=6) == 1.0
    assert recall_at_k(expected, retrieved, k=1) == 0.0


def test_mrr_uses_first_relevant_rank():
    assert mean_reciprocal_rank(["RFC-002"], ["RFC-001", "RFC-002"]) == pytest.approx(0.5)
    assert mean_reciprocal_rank(["RFC-002"], ["RFC-009"]) == 0.0


def test_citation_integrity_recomputes_quotes_against_chunk_content():
    citations = [
        {"chunk_id": "a", "verbatim_quote": "retención de 365 días"},
        {"chunk_id": "b", "verbatim_quote": "texto alterado"},
    ]
    contents = {"a": "La retención de 365 días aplica.", "b": "otra cosa"}
    assert citation_integrity(citations, contents) == pytest.approx(0.5)


def test_abstention_accuracy_scores_only_abstention_cases():
    rows = [
        {"expected_status": "insufficient_evidence", "status": "insufficient_evidence"},
        {"expected_status": "insufficient_evidence", "status": "answered"},
        {"expected_status": "answered", "status": "answered"},
    ]
    assert abstention_accuracy(rows) == pytest.approx(0.5)


def test_voting_rejection_rate_counts_rejected_by_voting():
    claims = [
        {"status": "verified"},
        {"status": "rejected_by_voting"},
        {"status": "rejected_ungrounded"},
    ]
    assert voting_rejection_rate(claims) == pytest.approx(1 / 3)


def test_percentile_handles_even_and_odd_samples():
    assert percentile([10, 20, 30, 40], 50) == pytest.approx(25.0)
    assert percentile([10, 20, 30], 50) == pytest.approx(20.0)
    assert percentile([], 95) == 0.0
