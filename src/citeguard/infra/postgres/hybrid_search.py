"""Parameterized dense + lexical search over PostgreSQL with reciprocal rank fusion."""

from collections.abc import Sequence
from typing import Any, LiteralString, cast

from psycopg import sql as psycopg_sql
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from citeguard.core.contracts import DocumentStatus, RetrievedChunk, SubQuery
from citeguard.core.rrf import reciprocal_rank_fusion

_FILTERS = """
WHERE (%(status)s::text IS NULL OR d.status = %(status)s)
  AND (%(category)s::text IS NULL OR d.category = %(category)s)
  AND (cardinality(%(doc_ids)s::text[]) = 0 OR d.doc_id = ANY(%(doc_ids)s))
"""

_DENSE_SQL = f"""
SELECT c.id, d.doc_id, d.title, d.version, d.status, c.section_path, c.content
FROM ingestion_documentchunk c
JOIN ingestion_document d ON d.id = c.document_id
{_FILTERS}
ORDER BY c.embedding <=> %(embedding)s::vector
LIMIT %(limit)s
"""

_LEXICAL_SQL = f"""
SELECT c.id, d.doc_id, d.title, d.version, d.status, c.section_path, c.content
FROM ingestion_documentchunk c
JOIN ingestion_document d ON d.id = c.document_id
{_FILTERS}
  AND c.search_vector @@ websearch_to_tsquery('simple', %(keywords)s)
ORDER BY ts_rank_cd(c.search_vector, websearch_to_tsquery('simple', %(keywords)s)) DESC, c.id
LIMIT %(limit)s
"""

_STATEMENT_TIMEOUT_MS = 3000
_KEYWORDS_MAX_CHARS = 500


class PostgresHybridSearchStore:
    """Dense pgvector and lexical tsvector retrieval fused with RRF."""

    def __init__(self, dsn: str, pool_min: int = 1, pool_max: int = 4) -> None:
        self._dsn = dsn
        self._pool_min = pool_min
        self._pool_max = pool_max
        self._pool: AsyncConnectionPool | None = None

    async def open(self) -> None:
        if self._pool is not None:
            return
        pool = AsyncConnectionPool(
            conninfo=self._dsn,
            min_size=self._pool_min,
            max_size=self._pool_max,
            open=False,
            kwargs={"options": f"-c statement_timeout={_STATEMENT_TIMEOUT_MS}"},
        )
        await pool.open()
        self._pool = pool

    async def close(self) -> None:
        if self._pool is None:
            return
        pool, self._pool = self._pool, None
        await pool.close()

    async def execute(self, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        if self._pool is None:
            raise RuntimeError("search store is not open")
        async with (
            self._pool.connection() as connection,
            connection.cursor(row_factory=dict_row) as cursor,
        ):
            await cursor.execute(psycopg_sql.SQL(cast("LiteralString", sql)), params)
            if cursor.description is None:
                return []
            return await cursor.fetchall()

    async def search(
        self,
        subquery: SubQuery,
        embedding: Sequence[float],
        k_dense: int = 15,
        k_lexical: int = 15,
        mode: str = "hybrid",
    ) -> list[RetrievedChunk]:
        if mode not in ("dense", "hybrid"):
            raise ValueError(f"unknown search mode: {mode}")
        keywords = (" ".join(subquery.lexical_keywords) or subquery.semantic_query)[
            :_KEYWORDS_MAX_CHARS
        ]
        filters = subquery.filters
        status = filters.doc_status.value if filters.doc_status is not None else None
        params = {
            "status": status,
            "category": filters.category,
            "doc_ids": filters.doc_ids,
            "keywords": keywords,
        }

        dense_rows = await self.execute(
            _DENSE_SQL,
            params
            | {
                "embedding": _vector_literal(embedding),
                "limit": k_dense,
            },
        )
        lexical_rows = await self.execute(
            _LEXICAL_SQL,
            params | {"limit": k_lexical},
        )

        dense_hits = [
            _to_chunk(row, dense_rank=rank) for rank, row in enumerate(dense_rows, start=1)
        ]
        if mode == "dense":
            return [
                hit.model_copy(update={"lexical_rank": None, "rrf_score": 1.0 / (60 + rank)})
                for rank, hit in enumerate(dense_hits[:6], start=1)
            ]
        lexical_hits = [
            _to_chunk(row, lexical_rank=rank) for rank, row in enumerate(lexical_rows, start=1)
        ]
        return reciprocal_rank_fusion(dense_hits, lexical_hits, k=60, top_k=6)


def _vector_literal(embedding: Sequence[float]) -> str:
    return "[" + ",".join(repr(float(value)) for value in embedding) + "]"


def _to_chunk(
    row: dict[str, Any],
    *,
    dense_rank: int | None = None,
    lexical_rank: int | None = None,
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=row["id"],
        doc_id=row["doc_id"],
        title=row["title"],
        version=row["version"],
        status=DocumentStatus(row["status"]),
        section_path=row["section_path"],
        content=row["content"],
        dense_rank=dense_rank,
        lexical_rank=lexical_rank,
        rrf_score=0.0,
    )
