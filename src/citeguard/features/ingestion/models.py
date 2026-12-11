"""Knowledge tables for ingested documents and their embeddings."""

import uuid

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from pgvector.django import HnswIndex, VectorField


class Document(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doc_id = models.CharField(max_length=64, db_index=True)
    version = models.CharField(max_length=32)
    title = models.CharField(max_length=255)
    status = models.CharField(max_length=16, db_index=True)
    category = models.CharField(max_length=64, db_index=True)
    effective_date = models.DateField(null=True)
    tags = models.JSONField(default=list)
    source_path = models.CharField(max_length=512, unique=True)
    content_sha256 = models.CharField(max_length=64)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [  # noqa: RUF012 - Django model API uses mutable class attributes
            models.UniqueConstraint(
                fields=["doc_id", "version"],
                name="unique_document_doc_version",
            )
        ]


class DocumentChunk(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    chunk_index = models.PositiveIntegerField()
    section_path = models.CharField(max_length=512)
    content = models.TextField()
    char_count = models.PositiveIntegerField()
    embedding = VectorField(dimensions=settings.EMBEDDING_DIMENSIONS)
    search_vector = SearchVectorField(null=True)

    class Meta:
        constraints = [  # noqa: RUF012 - Django model API uses mutable class attributes
            models.UniqueConstraint(
                fields=["document", "chunk_index"],
                name="unique_chunk_document_index",
            )
        ]
        indexes = [  # noqa: RUF012 - Django model API uses mutable class attributes
            HnswIndex(
                name="ingestion_chunk_embedding_hnsw",
                fields=["embedding"],
                opclasses=["vector_cosine_ops"],
                m=16,
                ef_construction=64,
            ),
            GinIndex(name="ingestion_chunk_search_gin", fields=["search_vector"]),
        ]
