"""Static API-key authentication and process-local rate limiting."""

from __future__ import annotations

import secrets
import time

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from ninja.errors import HttpError

_WINDOW_SECONDS = 60
_hits: dict[tuple[str, str], list[float]] = {}


def reset_rate_limits() -> None:
    """Forget every recorded hit; intended for tests and process restarts."""
    _hits.clear()


def _client_ip(request: HttpRequest) -> str:
    return request.META.get("REMOTE_ADDR") or "unknown"


def _presented_token(request: HttpRequest) -> str:
    api_key = request.headers.get("X-API-Key", "")
    if api_key:
        return api_key
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() == "bearer":
        return token.strip()
    return ""


def require_api_key(request: HttpRequest) -> None:
    """Reject unauthenticated requests; fail closed when no token is configured."""
    expected = settings.API_AUTH_TOKEN
    if not expected:
        if not settings.DEBUG:
            raise HttpError(503, "API authentication is not configured")
        return
    presented = _presented_token(request)
    if not presented or not secrets.compare_digest(presented, expected):
        raise HttpError(401, "invalid or missing API key")


def check_rate_limit(request: HttpRequest, scope: str, limit: int) -> HttpResponse | None:
    """Record a hit and return a 429 response once the per-minute limit is exceeded."""
    now = time.monotonic()
    key = (scope, _client_ip(request))
    hits = [hit for hit in _hits.get(key, []) if now - hit < _WINDOW_SECONDS]
    if len(hits) >= limit:
        retry_after = max(1, int(_WINDOW_SECONDS - (now - hits[0])))
        _hits[key] = hits
        return HttpResponse(status=429, headers={"Retry-After": str(retry_after)})
    hits.append(now)
    _hits[key] = hits
    return None
