"""Reciprocal rank fusion and evidence consolidation for the pure core."""

from uuid import UUID

from citeguard.core.contracts import RetrievedChunk


def reciprocal_rank_fusion(
    dense_hits: list[RetrievedChunk],
    lexical_hits: list[RetrievedChunk],
    k: int = 60,
    top_k: int = 6,
) -> list[RetrievedChunk]:
    """Fuse two ranked lists with 1-based ranks, deduplicating by chunk_id."""
    if k < 0:
        raise ValueError("k must be non-negative")
    if top_k < 0:
        raise ValueError("top_k must be non-negative")
    scores: dict[UUID, float] = {}
    first_seen: dict[UUID, RetrievedChunk] = {}
    dense_ranks: dict[UUID, int | None] = {}
    lexical_ranks: dict[UUID, int | None] = {}
    for rank, hit in enumerate(dense_hits, start=1):
        chunk_id = hit.chunk_id
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
        first_seen.setdefault(chunk_id, hit)
        dense_ranks.setdefault(chunk_id, hit.dense_rank if hit.dense_rank is not None else rank)
    for rank, hit in enumerate(lexical_hits, start=1):
        chunk_id = hit.chunk_id
        scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + rank)
        first_seen.setdefault(chunk_id, hit)
        lexical_ranks.setdefault(
            chunk_id, hit.lexical_rank if hit.lexical_rank is not None else rank
        )
    ordered = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], str(chunk_id)))
    return [
        first_seen[chunk_id].model_copy(
            update={
                "rrf_score": scores[chunk_id],
                "dense_rank": dense_ranks.get(chunk_id),
                "lexical_rank": lexical_ranks.get(chunk_id),
            }
        )
        for chunk_id in ordered[:top_k]
    ]


def consolidate_evidence_pool(
    per_subquery_chunks: list[list[RetrievedChunk]],
    max_chars: int = 24000,
) -> list[RetrievedChunk]:
    """Sum scores per chunk_id, order descending, and cap accumulated content length."""
    if max_chars < 0:
        raise ValueError("max_chars must be non-negative")
    scores: dict[UUID, float] = {}
    first_seen: dict[UUID, RetrievedChunk] = {}
    for chunks in per_subquery_chunks:
        for item in chunks:
            if len(item.content) > max_chars:
                raise ValueError("chunk content exceeds max_chars")
            chunk_id = item.chunk_id
            scores[chunk_id] = scores.get(chunk_id, 0.0) + item.rrf_score
            first_seen.setdefault(chunk_id, item)
    ordered = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], str(chunk_id)))

    selected: list[RetrievedChunk] = []
    total_chars = 0
    for position, chunk_id in enumerate(ordered):
        item = first_seen[chunk_id]
        if position > 0 and total_chars + len(item.content) > max_chars:
            break
        selected.append(item.model_copy(update={"rrf_score": scores[chunk_id]}))
        total_chars += len(item.content)
    return selected
