"""Lazy dependency container selecting fake or OpenAI-compatible providers."""

from __future__ import annotations

from typing import Any

from citeguard.config.env import Settings
from citeguard.features.ingestion.repository import DjangoDocumentRepository
from citeguard.features.ingestion.service import IngestionService
from citeguard.features.research.repository import DjangoResearchRepository
from citeguard.features.research.service import OrchestratorSettings, ResearchOrchestrator
from citeguard.infra.llm.embeddings import OpenAICompatEmbeddingProvider
from citeguard.infra.llm.fake import FakeEmbeddingProvider, FakeLLMProvider
from citeguard.infra.llm.openai_compat import OpenAICompatProvider
from citeguard.infra.postgres.hybrid_search import PostgresHybridSearchStore
from citeguard.infra.protocols import DocumentRepository, EmbeddingProvider, LLMProvider


class Container:
    """Build shared adapters lazily and release them once."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings if settings is not None else Settings()
        self._llm: LLMProvider | None = None
        self._embeddings: EmbeddingProvider | None = None
        self._ingestion: IngestionService | None = None
        self._runs: DjangoResearchRepository | None = None
        self._documents: DocumentRepository | None = None
        self._search: Any = None
        self._orchestrator: ResearchOrchestrator | None = None
        self._closed = False

    @property
    def llm(self) -> LLMProvider:
        if self._llm is None:
            provider = self._settings.llm_provider
            if provider == "fake":
                self._llm = FakeLLMProvider(auto=True)
            elif provider == "openai":
                self._llm = OpenAICompatProvider(
                    base_url=self._settings.llm_base_url,
                    api_key=self._settings.llm_api_key.get_secret_value(),
                    timeout=30.0,
                )
            else:
                raise ValueError(f"unknown LLM_PROVIDER: {provider}")
        return self._llm

    @property
    def embeddings(self) -> EmbeddingProvider:
        if self._embeddings is None:
            provider = self._settings.llm_provider
            if provider == "fake":
                self._embeddings = FakeEmbeddingProvider(self._settings.embedding_dimensions)
            elif provider == "openai":
                self._embeddings = OpenAICompatEmbeddingProvider(
                    base_url=self._settings.llm_base_url,
                    api_key=self._settings.llm_api_key.get_secret_value(),
                    model=self._settings.embedding_model,
                    dimensions=self._settings.embedding_dimensions,
                    timeout=30.0,
                )
            else:
                raise ValueError(f"unknown LLM_PROVIDER: {provider}")
        return self._embeddings

    @property
    def ingestion(self) -> IngestionService:
        if self._ingestion is None:
            self._ingestion = IngestionService(self.embeddings)
        return self._ingestion

    @property
    def runs(self) -> DjangoResearchRepository:
        if self._runs is None:
            self._runs = DjangoResearchRepository()
        return self._runs

    @property
    def documents(self) -> DocumentRepository:
        if self._documents is None:
            self._documents = DjangoDocumentRepository()
        return self._documents

    async def search(self) -> Any:
        if self._search is None:
            store = PostgresHybridSearchStore(self._settings.database_url)
            await store.open()
            self._search = store
        return self._search

    async def orchestrator(self) -> ResearchOrchestrator:
        if self._orchestrator is None:
            max_tokens = self._settings.max_tokens_per_run
            if self._settings.llm_provider == "fake":
                # Fake tokens are synthetic; the demo should not hit a fake budget ceiling.
                max_tokens = max(max_tokens, 1_000_000)
            self._orchestrator = ResearchOrchestrator(
                self.llm,
                self.embeddings,
                await self.search(),
                self.documents,
                self.runs,
                OrchestratorSettings(
                    max_concurrency=self._settings.max_concurrency,
                    max_cost_usd=self._settings.max_cost_usd,
                    max_tokens_per_run=max_tokens,
                ),
            )
        return self._orchestrator

    async def aclose(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._search is not None:
            await self._search.close()
        for provider in (self._llm, self._embeddings):
            close = getattr(provider, "aclose", None)
            if close is not None:
                await close()


_container: Container | None = None


def get_container() -> Container:
    global _container
    if _container is None:
        _container = Container()
    return _container


def reset_container() -> None:
    global _container
    _container = None
