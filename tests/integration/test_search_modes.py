"""Dense-only vs hybrid search modes (Phase 5 baseline)."""

from pathlib import Path

import pytest

from citeguard.core.contracts import DocumentStatus, SearchFilters, SubQuery
from citeguard.features.ingestion.service import IngestionService
from citeguard.infra.llm.fake import FakeEmbeddingProvider
from citeguard.infra.postgres.hybrid_search import PostgresHybridSearchStore


@pytest.fixture
async def store(postgres_dsn: str):
    s = PostgresHybridSearchStore(postgres_dsn)
    await s.open()
    try:
        yield s
    finally:
        await s.close()


@pytest.fixture
async def ingested(corpus_root: Path):
    await IngestionService(FakeEmbeddingProvider(1536)).ingest_path(corpus_root)


def _sub() -> SubQuery:
    return SubQuery(
        subquery_id="s1",
        semantic_query="ERR_RL_4291 rate limit",
        lexical_keywords=["ERR_RL_4291"],
        filters=SearchFilters(doc_status=DocumentStatus.ACTIVE),
    )


@pytest.mark.django_db(transaction=True)
async def test_dense_mode_returns_only_dense_ranks(store, ingested):
    q = _sub()
    emb = (await FakeEmbeddingProvider(1536).embed([q.semantic_query]))[0]
    results = await store.search(q, emb, mode="dense")
    assert results and len(results) <= 6
    assert all(r.lexical_rank is None for r in results)
    assert any(r.dense_rank is not None for r in results)


@pytest.mark.django_db(transaction=True)
async def test_hybrid_mode_can_expose_lexical_ranks_and_is_default(store, ingested):
    q = _sub()
    emb = (await FakeEmbeddingProvider(1536).embed([q.semantic_query]))[0]
    hybrid = await store.search(q, emb, mode="hybrid")
    default = await store.search(q, emb)
    assert [r.chunk_id for r in default] == [r.chunk_id for r in hybrid]
    assert any(r.lexical_rank is not None for r in hybrid)


@pytest.mark.django_db(transaction=True)
async def test_invalid_mode_raises(store):
    q = _sub()
    emb = [0.0] * 1536
    with pytest.raises(ValueError):
        await store.search(q, emb, mode="bogus")
