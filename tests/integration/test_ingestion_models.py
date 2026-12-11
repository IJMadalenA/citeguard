"""Schema tests for ingestion models on real PostgreSQL (Phase 2, Task 2)."""

import uuid
from datetime import date

import pytest
from django.db import DataError, IntegrityError, connection, transaction

from citeguard.features.ingestion.models import Document, DocumentChunk

EMBEDDING_DIMENSIONS = 1536


def _embedding(fill: float = 0.0) -> list[float]:
    vector = [fill] * EMBEDDING_DIMENSIONS
    vector[0] = 1.0
    return vector


def _document(**overrides: object) -> Document:
    values: dict[str, object] = {
        "doc_id": "RFC-900",
        "version": "1.0",
        "title": "Model contract",
        "status": "active",
        "category": "test",
        "effective_date": date(2026, 1, 1),
        "tags": ["model"],
        "source_path": "corpus/RFC-900-model.md",
        "content_sha256": "a" * 64,
    }
    values.update(overrides)
    return Document.objects.create(**values)  # ty: ignore[missing-attribute]


def _chunk(document: Document, chunk_index: int = 0, **overrides: object) -> DocumentChunk:
    values: dict[str, object] = {
        "document": document,
        "chunk_index": chunk_index,
        "section_path": "RFC-900 > Scope",
        "content": "Chunk content.",
        "char_count": 13,
        "embedding": _embedding(0.01),
    }
    values.update(overrides)
    return DocumentChunk.objects.create(**values)  # ty: ignore[missing-attribute]


@pytest.mark.django_db(transaction=True)
def test_document_and_chunk_round_trip_with_1536_dimension_embedding():
    document = _document()
    chunk = _chunk(document)

    stored = DocumentChunk.objects.select_related("document").get(pk=chunk.pk)  # ty: ignore[missing-attribute]

    assert isinstance(document.id, uuid.UUID)
    assert isinstance(stored.id, uuid.UUID)
    assert stored.document.doc_id == "RFC-900"
    assert stored.document.version == "1.0"
    assert stored.section_path == "RFC-900 > Scope"
    assert stored.char_count == 13
    assert len(stored.embedding) == EMBEDDING_DIMENSIONS


@pytest.mark.django_db(transaction=True)
def test_duplicate_doc_id_and_version_is_rejected():
    _document()

    with pytest.raises(IntegrityError), transaction.atomic():
        _document(source_path="corpus/RFC-900-model-copy.md")

    assert Document.objects.count() == 1  # ty: ignore[missing-attribute]


@pytest.mark.django_db(transaction=True)
def test_duplicate_document_and_chunk_index_is_rejected():
    document = _document()
    _chunk(document, chunk_index=0)

    with pytest.raises(IntegrityError), transaction.atomic():
        _chunk(document, chunk_index=0, content="Duplicate index.")

    assert DocumentChunk.objects.count() == 1  # ty: ignore[missing-attribute]


@pytest.mark.django_db(transaction=True)
def test_embedding_with_wrong_dimension_is_rejected():
    document = _document()

    with pytest.raises(DataError):
        _chunk(document, embedding=[0.1, 0.2, 0.3])

    assert DocumentChunk.objects.count() == 0  # ty: ignore[missing-attribute]


@pytest.mark.django_db(transaction=True)
def test_documentchunk_uses_hnsw_and_gin_indexes():
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT indexdef
            FROM pg_indexes
            WHERE schemaname = 'public' AND tablename = 'ingestion_documentchunk'
            """
        )
        definitions = [" ".join(row[0].split()) for row in cursor.fetchall()]

    hnsw_indexes = [definition for definition in definitions if "USING hnsw" in definition]
    assert len(hnsw_indexes) == 1, definitions
    assert "vector_cosine_ops" in hnsw_indexes[0]
    assert "m='16'" in hnsw_indexes[0]
    assert "ef_construction='64'" in hnsw_indexes[0]

    gin_indexes = [
        definition
        for definition in definitions
        if "USING gin" in definition and "search_vector" in definition
    ]
    assert len(gin_indexes) == 1, definitions
