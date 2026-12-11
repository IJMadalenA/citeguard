"""Public health endpoint checking PostgreSQL and pgvector availability."""

from asgiref.sync import sync_to_async
from django.db import connection
from django.http import HttpRequest
from ninja import Router, Status

router = Router(tags=["health"])


def _probe() -> tuple[bool, bool]:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.execute("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            vector = cursor.fetchone() is not None
    except Exception:
        return False, False
    return True, vector


@router.get("")
async def health(request: HttpRequest) -> Status[dict[str, object]]:
    database, vector = await sync_to_async(_probe)()
    ok = database and vector
    return Status(
        200 if ok else 503,
        {
            "status": "ok" if ok else "degraded",
            "database": database,
            "vector": vector,
        },
    )
