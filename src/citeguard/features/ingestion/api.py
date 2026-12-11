"""HTTP endpoints for ingesting and listing corpus documents."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from asgiref.sync import sync_to_async
from django.conf import settings
from django.http import HttpRequest, HttpResponse
from ninja import Query, Router
from ninja.errors import HttpError

from citeguard.config.container import get_container
from citeguard.config.security import check_rate_limit, require_api_key
from citeguard.features.ingestion.models import Document
from citeguard.features.ingestion.schemas import DocumentOut, IngestRequest, IngestResponse
from citeguard.features.ingestion.service import (
    DocumentTooLargeError,
    FrontmatterTooLargeError,
    IngestionPathError,
    TooManyTagsError,
    resolve_document_path,
)

router = Router(tags=["documents"])


def _resolve_corpus_target(path: str) -> Path:
    """Resolve a request path inside the corpus root or raise a path error."""
    root = settings.CORPUS_ROOT.resolve(strict=True)
    raw = Path(path)
    if raw.is_absolute() or ".." in raw.parts:
        raise IngestionPathError(f"unsafe corpus path: {path}")
    for index in range(1, len(raw.parts) + 1):
        if root.joinpath(*raw.parts[:index]).is_symlink():
            raise IngestionPathError(f"symlinks are not allowed: {path}")
    candidate = root / raw
    resolved = candidate.resolve(strict=True)
    if not resolved.is_relative_to(root):
        raise IngestionPathError(f"path escapes corpus root: {path}")
    if resolved.is_dir():
        return resolved
    return resolve_document_path(root, candidate).parent


def _list_documents(
    status: str | None,
    category: str | None,
    limit: int,
    offset: int,
) -> list[dict[str, Any]]:
    queryset = Document._default_manager.all()
    if status is not None:
        queryset = queryset.filter(status=status)
    if category is not None:
        queryset = queryset.filter(category=category)
    return list(
        queryset.order_by("doc_id", "version")[offset : offset + limit].values(
            "doc_id", "title", "version", "status", "category"
        )
    )


@router.post("/ingest", response=IngestResponse)
async def ingest_document(
    request: HttpRequest, payload: IngestRequest
) -> IngestResponse | HttpResponse:
    require_api_key(request)
    limited = check_rate_limit(request, "ingest", settings.RATE_LIMIT_INGEST_PER_MINUTE)
    if limited is not None:
        return limited
    try:
        target = _resolve_corpus_target(payload.path)
        report = await get_container().ingestion.ingest_path(target)
    except DocumentTooLargeError as exc:
        raise HttpError(413, str(exc)) from exc
    except (FrontmatterTooLargeError, TooManyTagsError, ValueError) as exc:
        raise HttpError(422, str(exc)) from exc
    except IngestionPathError as exc:
        raise HttpError(400, str(exc)) from exc
    except FileNotFoundError as exc:
        raise HttpError(400, "corpus path not found") from exc
    return IngestResponse(
        documents_seen=report.documents_seen,
        created=report.created,
        updated=report.updated,
        skipped=report.skipped,
        chunks_written=report.chunks_written,
    )


@router.get("", response=list[DocumentOut])
async def list_documents(
    request: HttpRequest,
    status: str | None = None,
    category: str | None = None,
    limit: int = Query(50, ge=1, le=100),  # ty: ignore[not-callable]
    offset: int = Query(0, ge=0),  # ty: ignore[not-callable]
) -> list[dict[str, Any]]:
    require_api_key(request)
    return await sync_to_async(_list_documents)(status, category, limit, offset)
