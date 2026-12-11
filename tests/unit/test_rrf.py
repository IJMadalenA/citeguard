"""Reciprocal rank fusion and evidence consolidation tests."""

from uuid import UUID

import pytest

from citeguard.core.contracts import DocumentStatus, RetrievedChunk
from citeguard.core.rrf import consolidate_evidence_pool, reciprocal_rank_fusion

A = "00000000-0000-0000-0000-00000000000a"
B = "00000000-0000-0000-0000-00000000000b"
C = "00000000-0000-0000-0000-00000000000c"


def chunk(chunk_id: str, content: str = "content", score: float = 0.0) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=UUID(chunk_id),
        doc_id="RFC-001",
        title="Title",
        version="1.0",
        status=DocumentStatus.ACTIVE,
        section_path="RFC-001 > Scope",
        content=content,
        rrf_score=score,
    )


def ids(chunks: list[RetrievedChunk]) -> list[str]:
    return [str(item.chunk_id) for item in chunks]


def test_fusion_uses_one_based_ranks_and_sums_scores() -> None:
    result = reciprocal_rank_fusion([chunk(A), chunk(B)], [chunk(B), chunk(C)], top_k=3)
    assert ids(result) == [B, A, C]
    scores = {str(item.chunk_id): item.rrf_score for item in result}
    assert scores[A] == pytest.approx(1 / 61)
    assert scores[B] == pytest.approx(1 / 61 + 1 / 62)
    assert scores[C] == pytest.approx(1 / 62)


def test_fusion_ties_are_ordered_by_chunk_id_not_input_order() -> None:
    dense_first = reciprocal_rank_fusion([chunk(A)], [chunk(B)], top_k=2)
    lexical_first = reciprocal_rank_fusion([chunk(B)], [chunk(A)], top_k=2)
    assert ids(dense_first) == [A, B]
    assert ids(lexical_first) == [A, B]


def test_fusion_respects_top_k() -> None:
    result = reciprocal_rank_fusion([chunk(A), chunk(B)], [chunk(B), chunk(C)], top_k=2)
    assert ids(result) == [B, A]
    assert len(result) == 2


def test_fusion_custom_k_changes_the_denominator() -> None:
    no_offset = reciprocal_rank_fusion([chunk(A)], [], k=0, top_k=1)
    ten_offset = reciprocal_rank_fusion([chunk(A)], [], k=10, top_k=1)
    assert no_offset[0].rrf_score == pytest.approx(1.0)
    assert ten_offset[0].rrf_score == pytest.approx(1 / 11)


def test_fusion_empty_inputs_return_empty() -> None:
    assert reciprocal_rank_fusion([], [], top_k=6) == []


def test_consolidation_sums_scores_deduplicates_and_orders_desc() -> None:
    pool = [
        [chunk(A, "a" * 10, 0.5)],
        [chunk(A, "a" * 10, 0.7)],
        [chunk(B, "b" * 10, 0.1)],
        [chunk(C, "c" * 10, 0.3)],
    ]
    result = consolidate_evidence_pool(pool)
    assert ids(result) == [A, C, B]
    scores = {str(item.chunk_id): item.rrf_score for item in result}
    assert scores[A] == pytest.approx(1.2)
    assert scores[C] == pytest.approx(0.3)
    assert scores[B] == pytest.approx(0.1)


def test_consolidation_deduplicates_and_caps_accumulated_length() -> None:
    pool = consolidate_evidence_pool(
        [
            [chunk(A, "a" * 10, 0.5)],
            [chunk(A, "a" * 10, 0.7)],
            [chunk(B, "b" * 10, 0.1)],
        ],
        max_chars=15,
    )
    assert ids(pool) == [A]
    assert pool[0].rrf_score == pytest.approx(1.2)


def test_consolidation_stops_at_first_chunk_that_does_not_fit() -> None:
    pool = consolidate_evidence_pool(
        [
            [chunk(A, "a" * 10, 0.3)],
            [chunk(B, "b" * 10, 0.2)],
            [chunk(C, "c" * 5, 0.1)],
        ],
        max_chars=15,
    )
    assert ids(pool) == [A]


def test_consolidation_always_keeps_first_chunk_even_when_over_cap() -> None:
    pool = consolidate_evidence_pool([[chunk(A, "a" * 100, 1.0)]], max_chars=10)
    assert ids(pool) == [A]


def test_consolidation_empty_pool_returns_empty() -> None:
    assert consolidate_evidence_pool([]) == []


@pytest.mark.parametrize("k", [0, -1])
def test_fusion_rejects_non_positive_k(k: int) -> None:
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([chunk(A)], [], k=k)


def test_fusion_rejects_negative_top_k() -> None:
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([chunk(A)], [], top_k=-1)


def test_consolidation_rejects_negative_max_chars() -> None:
    with pytest.raises(ValueError):
        consolidate_evidence_pool([[chunk(A)]], max_chars=-1)


def test_consolidation_exact_cap_includes_all_exactly_fitting_chunks() -> None:
    pool = consolidate_evidence_pool(
        [
            [chunk(A, "a" * 10, 0.3)],
            [chunk(B, "b" * 10, 0.2)],
        ],
        max_chars=20,
    )
    assert ids(pool) == [A, B]


def test_consolidation_accumulates_scores_with_augmented_assignment() -> None:
    pool = consolidate_evidence_pool(
        [
            [chunk(A, "a", 0.1)],
            [chunk(A, "a", 0.2)],
            [chunk(A, "a", 0.3)],
        ],
        max_chars=10,
    )
    assert len(pool) == 1
    assert pool[0].rrf_score == pytest.approx(0.6)
