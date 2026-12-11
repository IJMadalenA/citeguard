"""Synchronous persistence helpers for idempotent ingestion."""

from collections.abc import Sequence

from django.contrib.postgres.search import SearchVector
from django.db import transaction
from django.db.models import Value

from citeguard.core.contracts import ChunkDraft, DocumentMeta, DocumentStatus
from citeguard.features.ingestion.models import Document, DocumentChunk


def get_document_sha(source_path: str) -> str | None:
    """Return the stored content hash for a resolved source path, if any."""
    # Type checkers cannot see Django's dynamically added `objects` manager.
    return (
        Document._default_manager.filter(source_path=source_path)
        .values_list("content_sha256", flat=True)
        .first()
    )


def persist_document(
    meta: DocumentMeta,
    source_path: str,
    content_sha256: str,
    chunks: Sequence[ChunkDraft],
    embeddings: Sequence[Sequence[float]],
) -> bool:
    """Create or replace a document and all its chunks atomically.

    Returns True when the document is new, False when an existing row was updated.
    """
    with transaction.atomic():
        document, created = Document._default_manager.update_or_create(
            source_path=source_path,
            defaults={
                "doc_id": meta.doc_id,
                "title": meta.title,
                "version": meta.version,
                "status": meta.status,
                "effective_date": meta.effective_date,
                "category": meta.category,
                "tags": meta.tags,
                "content_sha256": content_sha256,
            },
        )
        document.chunks.all().delete()
        DocumentChunk._default_manager.bulk_create(
            [
                DocumentChunk(
                    document=document,
                    chunk_index=draft.chunk_index,
                    section_path=draft.section_path,
                    content=draft.content,
                    char_count=len(draft.content),
                    embedding=list(vector),
                )
                for draft, vector in zip(chunks, embeddings, strict=True)
            ]
        )
        document.chunks.update(
            search_vector=SearchVector(
                Value(meta.doc_id),
                Value(meta.title),
                Value(meta.version),
                "section_path",
                "content",
                config="simple",
            )
        )
    return created


class DjangoDocumentRepository:
    """Read access to ingested document metadata."""

    async def list_documents(self) -> list[DocumentMeta]:
        return [
            DocumentMeta(
                doc_id=document.doc_id,
                title=document.title,
                version=document.version,
                status=DocumentStatus(document.status),
                effective_date=document.effective_date,
                category=document.category,
                tags=document.tags,
            )
            async for document in Document._default_manager.all()
        ]
