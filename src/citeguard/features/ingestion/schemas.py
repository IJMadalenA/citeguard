"""Request and response schemas for the documents API."""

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
