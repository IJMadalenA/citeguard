"""Hybrid dense+lexical PostgreSQL search tests (Phase 2, Task 4)."""

from pathlib import Path

import psycopg
import pytest
from asgiref.sync import sync_to_async
from citeguard.features.ingestion.service import IngestionService
from citeguard.infra.llm.fake import FakeEmbeddingProvider
from citeguard.infra.postgres.hybrid_search import PostgresHybridSearchStore
from django.db import connection

from citeguard.core.contracts import DocumentStatus, SearchFilters, SubQuery

EMBEDDING_DIMENSIONS = 1536


@pytest.fixture
async def store(postgres_dsn: str):
    search_store = PostgresHybridSearchStore(postgres_dsn, pool_min=1, pool_max=4)
    await search_store.open()
    try:
        yield search_store
    finally:
        await search_store.close()


@pytest.fixture
async def ingested_corpus(corpus_root: Path):
    service = IngestionService(FakeEmbeddingProvider(dimensions=EMBEDDING_DIMENSIONS))
    await service.ingest_path(corpus_root)


@pytest.fixture
def embeddings() -> FakeEmbeddingProvider:
    return FakeEmbeddingProvider(dimensions=EMBEDDING_DIMENSIONS)


def _subquery(
    semantic_query: str,
    *,
    keywords: list[str] | None = None,
    doc_ids: list[str] | None = None,
    category: str | None = None,
    status: DocumentStatus | None = DocumentStatus.ACTIVE,
) -> SubQuery:
    return SubQuery(
        subquery_id="s1",
        semantic_query=semantic_query,
        lexical_keywords=keywords or [],
        filters=SearchFilters(doc_status=status, category=category, doc_ids=doc_ids or []),
    )


async def _query_embedding(provider: FakeEmbeddingProvider, text: str) -> list[float]:
    vectors = await provider.embed([text])
    return vectors[0]


def _ingestion_schema_exists() -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT to_regclass('public.ingestion_document'),
                   to_regclass('public.ingestion_documentchunk')
            """
        )
        row = cursor.fetchone()
    return row is not None and all(value is not None for value in row)


@pytest.mark.django_db(transaction=True)
async def test_error_code_query_ranks_rfc_002_first(store, ingested_corpus, embeddings):
    subquery = _subquery("ERR_RL_4291", keywords=["ERR_RL_4291"])
    embedding = await _query_embedding(embeddings, subquery.semantic_query)

    results = await store.search(subquery, embedding)

    assert results
    assert results[0].doc_id == "RFC-002"
    assert results[0].rrf_score > 0
    assert len(results) <= 6


@pytest.mark.django_db(transaction=True)
async def test_active_filter_excludes_deprecated_pol_001_v1(store, ingested_corpus, embeddings):
    subquery = _subquery(
        "POL-001 retención de datos 90 días",
        keywords=["POL-001", "retención"],
    )
    embedding = await _query_embedding(embeddings, subquery.semantic_query)

    results = await store.search(subquery, embedding)

    assert results
    assert all(result.status == DocumentStatus.ACTIVE for result in results)
    pol_versions = {result.version for result in results if result.doc_id == "POL-001"}
    assert "2.0" in pol_versions
    assert "1.0" not in pol_versions


@pytest.mark.django_db(transaction=True)
async def test_doc_ids_filter_returns_only_requested_document(store, ingested_corpus, embeddings):
    subquery = _subquery(
        "cifrado en reposo AES-256",
        keywords=["AES-256"],
        doc_ids=["RFC-004"],
    )
    embedding = await _query_embedding(embeddings, subquery.semantic_query)

    results = await store.search(subquery, embedding)

    assert results
    assert {result.doc_id for result in results} == {"RFC-004"}


@pytest.mark.django_db(transaction=True)
async def test_injection_payload_is_parameterized_and_schema_survives(
    store, ingested_corpus, embeddings
):
    payload = "'; DROP TABLE ingestion_document; --"
    subquery = _subquery(payload, keywords=[payload], category=payload)
    embedding = await _query_embedding(embeddings, subquery.semantic_query)

    results = await store.search(subquery, embedding)

    assert isinstance(results, list)
    assert await sync_to_async(_ingestion_schema_exists)()


@pytest.mark.django_db(transaction=True)
async def test_statement_timeout_cancels_slow_query(store):
    with pytest.raises(psycopg.errors.QueryCanceled):
        await store.execute("SELECT pg_sleep(5)")


@pytest.mark.django_db(transaction=True)
async def test_fused_results_expose_dense_and_lexical_ranks(store, ingested_corpus, embeddings):
    subquery = _subquery("ERR_RL_4291", keywords=["ERR_RL_4291"])
    embedding = await _query_embedding(embeddings, subquery.semantic_query)

    results = await store.search(subquery, embedding)

    assert 0 < len(results) <= 6
    assert any(result.dense_rank is not None for result in results)
    assert any(result.lexical_rank is not None for result in results)
    assert all(
        result.dense_rank is not None or result.lexical_rank is not None for result in results
    )
