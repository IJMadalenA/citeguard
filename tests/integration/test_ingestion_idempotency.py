"""Idempotent ingestion and path-safety tests (Phase 2, Task 3)."""

import os
from pathlib import Path

import pytest
from asgiref.sync import sync_to_async
from django.db import connection

from citeguard.features.ingestion.models import Document, DocumentChunk
from citeguard.features.ingestion.service import (
    MAX_DOCUMENT_BYTES,
    MAX_FRONTMATTER_BYTES,
    MAX_TAGS,
    DocumentTooLargeError,
    FrontmatterTooLargeError,
    IngestionPathError,
    IngestionReport,
    IngestionService,
    TooManyTagsError,
    resolve_document_path,
)
from citeguard.infra.llm.fake import FakeEmbeddingProvider

EMBEDDING_DIMENSIONS = 1536


class RecordingEmbeddings:
    """Records texts before delegating to the deterministic fake provider."""

    def __init__(self) -> None:
        self._provider = FakeEmbeddingProvider(dimensions=EMBEDDING_DIMENSIONS)
        self.texts: list[str] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.texts.extend(texts)
        return await self._provider.embed(texts)


def _markdown(
    doc_id: str,
    title: str,
    *,
    version: str = "1.0",
    tags: list[str] | None = None,
    body: str = "Stable body text without magic query tokens.",
) -> str:
    tag_list = ", ".join(tags if tags is not None else ["sample"])
    return f"""---
doc_id: {doc_id}
title: {title}
version: "{version}"
status: active
effective_date: 2026-01-01
category: test
tags: [{tag_list}]
---

# {doc_id} — {title}

{body}

## 1. Details

More body text for {doc_id}.
"""


def _search_vector_matches(query: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM ingestion_documentchunk AS chunk
                JOIN ingestion_document AS document ON document.id = chunk.document_id
                WHERE chunk.search_vector @@ websearch_to_tsquery('simple', %s)
            )
            """,
            [query],
        )
        return bool(cursor.fetchone()[0])


@pytest.mark.django_db(transaction=True)
async def test_initial_ingestion_persists_documents_chunks_and_embeddings(sample_docs: Path):
    service = IngestionService(FakeEmbeddingProvider(dimensions=EMBEDDING_DIMENSIONS))

    report = await service.ingest_path(sample_docs)

    assert isinstance(report, IngestionReport)
    assert report.documents_seen == 2
    assert report.created == 2
    assert report.updated == 0
    assert report.skipped == 0
    assert report.chunks_written > 0
    assert len(report.embedded_texts) == report.chunks_written
    assert all(isinstance(text, str) and text for text in report.embedded_texts)
    assert await Document.objects.acount() == 2  # ty: ignore[missing-attribute]
    assert await DocumentChunk.objects.acount() == report.chunks_written  # ty: ignore[missing-attribute]

    chunk = await DocumentChunk.objects.select_related("document").afirst()  # ty: ignore[missing-attribute]
    assert chunk is not None
    assert len(chunk.embedding) == EMBEDDING_DIMENSIONS


@pytest.mark.django_db(transaction=True)
async def test_reingesting_unchanged_corpus_skips_every_document(sample_docs: Path):
    embeddings = RecordingEmbeddings()
    service = IngestionService(embeddings)
    first = await service.ingest_path(sample_docs)
    assert first.created == 2

    documents_before = [document async for document in Document.objects.order_by("doc_id")]  # ty: ignore[missing-attribute]
    sha_before = {document.doc_id: document.content_sha256 for document in documents_before}
    chunks_before = await DocumentChunk.objects.acount()  # ty: ignore[missing-attribute]
    embeddings.texts.clear()

    second = await service.ingest_path(sample_docs)

    assert second.documents_seen == 2
    assert second.created == 0
    assert second.updated == 0
    assert second.skipped == 2
    assert second.embedded_texts == []
    assert embeddings.texts == []
    assert await Document.objects.acount() == 2  # ty: ignore[missing-attribute]
    assert await DocumentChunk.objects.acount() == chunks_before  # ty: ignore[missing-attribute]

    documents_after = [document async for document in Document.objects.order_by("doc_id")]  # ty: ignore[missing-attribute]
    sha_after = {document.doc_id: document.content_sha256 for document in documents_after}
    assert sha_after == sha_before


@pytest.mark.django_db(transaction=True)
async def test_modified_document_replaces_its_chunks_and_only_reembeds_it(sample_docs: Path):
    embeddings = RecordingEmbeddings()
    service = IngestionService(embeddings)
    await service.ingest_path(sample_docs)

    alpha = await Document.objects.aget(doc_id="RFC-900")  # ty: ignore[missing-attribute]
    beta = await Document.objects.aget(doc_id="RFC-901")  # ty: ignore[missing-attribute]
    alpha_sha_before = alpha.content_sha256
    beta_sha_before = beta.content_sha256
    old_alpha_ids = {chunk.id async for chunk in DocumentChunk.objects.filter(document=alpha)}  # ty: ignore[missing-attribute]
    beta_ids = {chunk.id async for chunk in DocumentChunk.objects.filter(document=beta)}  # ty: ignore[missing-attribute]
    assert old_alpha_ids
    assert beta_ids

    alpha_path = sample_docs / "RFC-900-alpha.md"
    alpha_path.write_text(
        alpha_path.read_text(encoding="utf-8")
        + "\n## 2. Added\n\nREMARK-UNIQUE-900 requires a fresh embedding.\n",
        encoding="utf-8",
    )
    embeddings.texts.clear()

    report = await service.ingest_path(sample_docs)

    assert report.created == 0
    assert report.updated == 1
    assert report.skipped == 1

    alpha = await Document.objects.aget(doc_id="RFC-900")  # ty: ignore[missing-attribute]
    beta = await Document.objects.aget(doc_id="RFC-901")  # ty: ignore[missing-attribute]
    assert beta.content_sha256 == beta_sha_before
    assert alpha.content_sha256 != alpha_sha_before

    new_chunks = [
        chunk
        async for chunk in DocumentChunk.objects.filter(document=alpha).order_by("chunk_index")  # ty: ignore[missing-attribute]
    ]
    new_ids = {chunk.id for chunk in new_chunks}
    assert new_ids.isdisjoint(old_alpha_ids)
    assert len(new_chunks) == len(new_ids)
    assert [chunk.chunk_index for chunk in new_chunks] == list(range(len(new_chunks)))
    assert any("REMARK-UNIQUE-900" in chunk.content for chunk in new_chunks)

    assert len(report.embedded_texts) == len(new_chunks)
    assert embeddings.texts == report.embedded_texts
    assert all("BETA-UNIQUE-TOKEN" not in text for text in embeddings.texts)

    assert await DocumentChunk.objects.filter(document=beta).acount() == len(beta_ids)  # ty: ignore[missing-attribute]
    assert {chunk.id async for chunk in DocumentChunk.objects.filter(document=beta)} == beta_ids  # ty: ignore[missing-attribute]


@pytest.mark.django_db(transaction=True)
async def test_search_vector_indexes_title_and_version(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()
    document = _markdown(
        "RFC-905",
        "Quantum Banana Protocol",
        version="9.9",
        body="Stable body text without magic query tokens.",
    )
    (root / "RFC-905.md").write_text(document, encoding="utf-8")

    await IngestionService(FakeEmbeddingProvider(dimensions=EMBEDDING_DIMENSIONS)).ingest_path(root)

    assert await sync_to_async(_search_vector_matches)("banana")
    assert await sync_to_async(_search_vector_matches)("9.9")


def test_resolve_document_path_rejects_parent_directory_escape(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "inside.md").write_text("# inside\n", encoding="utf-8")
    outside = tmp_path / "escape.md"
    outside.write_text("# outside\n", encoding="utf-8")

    with pytest.raises(IngestionPathError):
        resolve_document_path(root, root / ".." / "escape.md")


def test_resolve_document_path_rejects_symlink(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()
    target = root / "real.md"
    target.write_text("# real\n", encoding="utf-8")
    link = root / "link.md"
    os.symlink(target, link)

    with pytest.raises(IngestionPathError):
        resolve_document_path(root, link)


def test_resolve_document_path_rejects_unsupported_extension(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()
    text_file = root / "notes.txt"
    text_file.write_text("not markdown\n", encoding="utf-8")

    with pytest.raises(IngestionPathError):
        resolve_document_path(root, text_file)


def test_resolve_document_path_enforces_max_document_bytes(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()
    exact = root / "exact.md"
    exact.write_bytes(b"x" * MAX_DOCUMENT_BYTES)
    assert resolve_document_path(root, exact) == exact.resolve()

    oversized = root / "oversized.md"
    oversized.write_bytes(b"x" * (MAX_DOCUMENT_BYTES + 1))

    with pytest.raises(DocumentTooLargeError):
        resolve_document_path(root, oversized)


@pytest.mark.django_db(transaction=True)
async def test_ingest_rejects_frontmatter_over_limit(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()
    padding = "#" + "x" * MAX_FRONTMATTER_BYTES
    document = f"""---
doc_id: RFC-903
title: Huge frontmatter
version: "1.0"
status: active
effective_date: 2026-01-01
category: test
tags: [big]
{padding}
---

# RFC-903 — Huge frontmatter

Body.
"""
    (root / "huge.md").write_text(document, encoding="utf-8")

    with pytest.raises(FrontmatterTooLargeError):
        await IngestionService(FakeEmbeddingProvider(dimensions=EMBEDDING_DIMENSIONS)).ingest_path(
            root
        )


@pytest.mark.django_db(transaction=True)
async def test_ingest_rejects_too_many_tags(tmp_path: Path):
    root = tmp_path / "corpus"
    root.mkdir()
    tags = [f"tag{index:02d}" for index in range(MAX_TAGS + 1)]
    document = _markdown("RFC-904", "Many tags", tags=tags)
    (root / "many-tags.md").write_text(document, encoding="utf-8")

    with pytest.raises(TooManyTagsError):
        await IngestionService(FakeEmbeddingProvider(dimensions=EMBEDDING_DIMENSIONS)).ingest_path(
            root
        )
