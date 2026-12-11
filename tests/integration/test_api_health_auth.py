"""HTTP tests for health, authentication and rate limiting (Phase 4, Task 3)."""

from pathlib import Path

import pytest
from django.test import AsyncClient, override_settings

pytestmark = pytest.mark.django_db(transaction=True)

AUTH_HEADERS = {"X-API-Key": "secret"}
PROTECTED_PATH = "/api/v1/documents"
HEALTH_PATH = "/api/v1/health"

VALID_DOCUMENT = """---
doc_id: RFC-900
title: Rate limit fixture
version: "1.0"
status: active
effective_date: 2026-01-01
category: test
tags: [rate-limit]
---
The rate limit fixture document has enough body text to be chunked.
"""


async def test_health_is_public_and_reports_database_and_vector(
    async_client: AsyncClient,
) -> None:
    response = await async_client.get(HEALTH_PATH)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] is True
    assert body["vector"] is True


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_protected_endpoint_without_api_key_returns_401(
    async_client: AsyncClient,
) -> None:
    response = await async_client.get(PROTECTED_PATH)

    assert response.status_code == 401


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_protected_endpoint_with_wrong_api_key_returns_401(
    async_client: AsyncClient,
) -> None:
    response = await async_client.get(PROTECTED_PATH, headers={"X-API-Key": "wrong"})

    assert response.status_code == 401


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_protected_endpoint_accepts_x_api_key(async_client: AsyncClient) -> None:
    response = await async_client.get(PROTECTED_PATH, headers=AUTH_HEADERS)

    assert response.status_code == 200


@override_settings(API_AUTH_TOKEN="secret", DEBUG=False)
async def test_protected_endpoint_accepts_bearer_token(async_client: AsyncClient) -> None:
    response = await async_client.get(PROTECTED_PATH, headers={"Authorization": "Bearer secret"})

    assert response.status_code == 200


@override_settings(API_AUTH_TOKEN="", DEBUG=False)
async def test_empty_server_token_fails_closed_with_503_but_health_stays_public(
    async_client: AsyncClient,
) -> None:
    protected = await async_client.get(PROTECTED_PATH)
    health = await async_client.get(HEALTH_PATH)

    assert protected.status_code == 503
    assert health.status_code == 200


async def test_ingest_rate_limit_returns_429_with_retry_after(
    async_client: AsyncClient, tmp_path: Path
) -> None:
    from citeguard.config.security import reset_rate_limits  # ty: ignore[import-not-found]

    (tmp_path / "RFC-900-rate-limit.md").write_text(VALID_DOCUMENT, encoding="utf-8")
    reset_rate_limits()
    try:
        with override_settings(
            API_AUTH_TOKEN="secret",
            DEBUG=False,
            CORPUS_ROOT=tmp_path,
            RATE_LIMIT_INGEST_PER_MINUTE=2,
        ):
            responses = [
                await async_client.post(
                    "/api/v1/documents/ingest",
                    data={"path": "."},
                    content_type="application/json",
                    headers=AUTH_HEADERS,
                )
                for _ in range(3)
            ]
    finally:
        reset_rate_limits()

    assert [response.status_code for response in responses] == [200, 200, 429]
    assert "Retry-After" in responses[-1].headers
