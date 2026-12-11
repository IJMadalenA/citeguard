"""Protocols and result types shared by infrastructure adapters."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from citeguard.core.contracts import DocumentMeta, RetrievedChunk, SubQuery

type LLMMessage = dict[str, str]


@dataclass(frozen=True, slots=True)
class LLMResult[T]:
    """Structured LLM output together with its accounting metadata."""

    value: T
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    cost_usd: float
    model: str


class LLMProvider(Protocol):
    """Structured-output chat completion provider."""

    async def complete_structured[T](
        self,
        model: str,
        messages: Sequence[LLMMessage],
        schema: type[T],
    ) -> LLMResult[T]: ...


class EmbeddingProvider(Protocol):
    """Embedding provider returning one L2-normalized vector per text."""

    async def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class HybridSearchStore(Protocol):
    """Dense plus lexical retrieval over ingested chunks."""

    async def search(
        self,
        subquery: SubQuery,
        embedding: Sequence[float],
        k_dense: int = 15,
        k_lexical: int = 15,
    ) -> list[RetrievedChunk]: ...


class DocumentRepository(Protocol):
    """Read access to ingested document metadata."""

    async def list_documents(self) -> Sequence[DocumentMeta]: ...


class ResearchRepository(Protocol):
    """Persistence boundary for research runs and their audit trail."""

    async def get_run(self, run_id: UUID) -> object | None: ...
