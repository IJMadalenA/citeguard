"""Request and response schemas for the documents API."""

from datetime import date, datetime

from ninja import Schema


class IngestRequest(Schema):
    path: str = "."


class IngestResponse(Schema):
    documents_seen: int
    created: int
    updated: int
    skipped: int
    chunks_written: int


class DocumentOut(Schema):
    doc_id: str
    title: str
    version: str
    status: str
    category: str


class ChunkOut(Schema):
    chunk_id: str
    chunk_index: int
    section_path: str
    content: str
    char_count: int


class DocumentVersionOut(DocumentOut):
    effective_date: date | None
    tags: list[str]
    source_path: str
    updated_at: datetime
    chunk_count: int


class DocumentDetailOut(DocumentVersionOut):
    chunks: list[ChunkOut]
