"""HTTP tests for the documents API (Phase 4, Task 4)."""

from pathlib import Path
from typing import Any, cast

import pytest
from django.http import HttpResponse
from django.test import AsyncClient, override_settings

from citeguard.features.ingestion.service import MAX_DOCUMENT_BYTES

pytestmark = pytest.mark.django_db(transaction=True)

AUTH_HEADERS = {"X-API-Key": "secret"}
INGEST_PATH = "/api/v1/documents/ingest"
LIST_PATH = "/api/v1/documents"

OVERSIZED_PREFIX = b"""---
doc_id: RFC-902
title: Oversized document
version: "1.0"
status: active
effective_date: 2026-01-01
category: test
tags: [oversized]
---
"""


def _api_settings(root: Path) -> override_settings:
    """Point the API at a temporary corpus and enable token auth."""
    return override_settings(CORPUS_ROOT=root, API_AUTH_TOKEN="secret", DEBUG=False)


async def _ingest(async_client: AsyncClient, path: str = ".") -> HttpResponse:
    return await async_client.post(
        INGEST_PATH,
        data={"path": path},
        content_type="application/json",
        headers=AUTH_HEADERS,
    )


def _json(response: HttpResponse) -> Any:
    """Decode a Django test response that ty types without the client-only json()."""
    return cast("Any", response).json()


async def test_ingest_reports_creation_then_skips_unchanged_documents(
    async_client: AsyncClient, sample_docs: Path
) -> None:
    with _api_settings(sample_docs):
        first = await _ingest(async_client)
        second = await _ingest(async_client)

    assert first.status_code == 200
    first_body = _json(first)
    assert first_body["documents_seen"] == 2
    assert first_body["created"] == 2
    assert first_body["updated"] == 0
    assert first_body["skipped"] == 0
    assert first_body["chunks_written"] > 0

    assert second.status_code == 200
    second_body = _json(second)
    assert second_body["documents_seen"] == 2
    assert second_body["created"] == 0
    assert second_body["updated"] == 0
    assert second_body["skipped"] == 2
    assert second_body["chunks_written"] == 0


async def test_list_returns_document_metadata_and_applies_filters_and_pagination(
    async_client: AsyncClient, sample_docs: Path
) -> None:
    with _api_settings(sample_docs):
        ingested = await _ingest(async_client)
        assert ingested.status_code == 200

        listing = await async_client.get(LIST_PATH, headers=AUTH_HEADERS)
        active = await async_client.get(
            LIST_PATH,
            query_params={"status": "active", "category": "test"},
            headers=AUTH_HEADERS,
        )
        deprecated = await async_client.get(
            LIST_PATH,
            query_params={"status": "deprecated"},
            headers=AUTH_HEADERS,
        )
        first_page = await async_client.get(
            LIST_PATH,
            query_params={"limit": 1, "offset": 0},
            headers=AUTH_HEADERS,
        )
        second_page = await async_client.get(
            LIST_PATH,
            query_params={"limit": 1, "offset": 1},
            headers=AUTH_HEADERS,
        )

    assert listing.status_code == 200
    documents = listing.json()
    assert isinstance(documents, list)
    assert len(documents) == 2
    assert {document["doc_id"] for document in documents} == {"RFC-900", "RFC-901"}
    for document in documents:
        assert {"doc_id", "title", "version", "status", "category"} <= document.keys()
        assert document["status"] == "active"
        assert document["category"] == "test"

    assert active.status_code == 200
    assert len(active.json()) == 2
    assert deprecated.status_code == 200
    assert deprecated.json() == []

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    first_ids = [document["doc_id"] for document in first_page.json()]
    second_ids = [document["doc_id"] for document in second_page.json()]
    assert len(first_ids) == 1
    assert len(second_ids) == 1
    assert first_ids != second_ids


@pytest.mark.parametrize("unsafe_path", ["../escape.md", "/etc/passwd", "notes.txt"])
async def test_ingest_rejects_traversal_absolute_and_non_markdown_paths_with_400(
    async_client: AsyncClient, sample_docs: Path, unsafe_path: str
) -> None:
    (sample_docs.parent / "escape.md").write_text("# escaped\n", encoding="utf-8")
    (sample_docs / "notes.txt").write_text("not markdown\n", encoding="utf-8")

    with _api_settings(sample_docs):
        response = await _ingest(async_client, unsafe_path)

    assert response.status_code == 400


async def test_ingest_rejects_symlink_with_400(
    async_client: AsyncClient, sample_docs: Path
) -> None:
    outside = sample_docs.parent / "outside.md"
    outside.write_text("# outside corpus\n", encoding="utf-8")
    (sample_docs / "link.md").symlink_to(outside)

    with _api_settings(sample_docs):
        response = await _ingest(async_client, "link.md")

    assert response.status_code == 400


async def test_ingest_rejects_document_above_one_mib_with_413(
    async_client: AsyncClient, sample_docs: Path
) -> None:
    oversized = sample_docs / "RFC-902-oversized.md"
    oversized.write_bytes(OVERSIZED_PREFIX + b"x" * MAX_DOCUMENT_BYTES)

    with _api_settings(sample_docs):
        response = await _ingest(async_client, oversized.name)

    assert response.status_code == 413


async def test_protected_documents_listing_requires_api_key(
    async_client: AsyncClient, sample_docs: Path
) -> None:
    with _api_settings(sample_docs):
        response = await async_client.get(LIST_PATH)

    assert response.status_code == 401
