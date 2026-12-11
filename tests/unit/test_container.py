"""Dependency container wiring tests (Phase 4, Task 2)."""

from typing import Any, ClassVar

import citeguard.config.container as container_module
import pytest
from citeguard.config.container import Container, get_container, reset_container

from citeguard.config.env import Settings
from citeguard.core.contracts import (
    DraftSynthesis,
    QueryPlan,
    RetrievalGrade,
    VerifierBallot,
)
from citeguard.features.ingestion.service import IngestionService
from citeguard.features.research.repository import DjangoResearchRepository
from citeguard.features.research.service import ResearchOrchestrator
from citeguard.infra.llm.fake import FakeEmbeddingProvider, FakeLLMProvider

_AUTO_KWARGS: Any = {"auto": True}


def _auto_messages() -> list[dict[str, str]]:
    return [
        {"role": "system", "content": "Responde con JSON válido y sin texto adicional."},
        {"role": "user", "content": "¿Qué retención aplica POL-001?"},
    ]


_FAKE_SETTINGS: Any = {
    "database_url": "postgres://citeguard:citeguard@127.0.0.1:5432/citeguard_test",
    "llm_provider": "fake",
    "embedding_dimensions": 8,
    "max_concurrency": 2,
}


def make_fake_settings() -> Settings:
    return Settings(**_FAKE_SETTINGS)


class _SpySearchStore:
    """In-memory replacement for the PostgreSQL search boundary."""

    instances: ClassVar[list["_SpySearchStore"]] = []

    def __init__(self, dsn: str, **_kwargs: object) -> None:
        self.dsn = dsn
        self.open_calls = 0
        self.close_calls = 0
        self.is_open = False
        _SpySearchStore.instances.append(self)

    async def open(self) -> None:
        self.open_calls += 1
        self.is_open = True

    async def close(self) -> None:
        self.close_calls += 1
        if self.close_calls > 1:
            raise AssertionError("search store closed more than once")
        self.is_open = False


class _RecordingChatProvider:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs

    async def aclose(self) -> None:
        pass


class _RecordingEmbeddingProvider:
    def __init__(self, **kwargs: object) -> None:
        self.kwargs = kwargs

    async def aclose(self) -> None:
        pass


@pytest.fixture(autouse=True)
def _reset_singleton() -> Any:
    reset_container()
    yield
    reset_container()


@pytest.fixture
def spy_store(monkeypatch: pytest.MonkeyPatch) -> type[_SpySearchStore]:
    _SpySearchStore.instances.clear()
    monkeypatch.setattr(container_module, "PostgresHybridSearchStore", _SpySearchStore)
    return _SpySearchStore


async def test_fake_wiring_builds_auto_providers_services_and_repositories(
    spy_store: type[_SpySearchStore],
) -> None:
    container = Container(make_fake_settings())

    assert isinstance(container.llm, FakeLLMProvider)
    assert isinstance(container.embeddings, FakeEmbeddingProvider)
    assert container.embeddings.dimensions == 8
    assert isinstance(container.ingestion, IngestionService)
    assert isinstance(container.runs, DjangoResearchRepository)
    assert hasattr(container.documents, "list_documents")

    result = await container.llm.complete_structured("fake-model", _auto_messages(), QueryPlan)

    assert isinstance(result.value, QueryPlan)
    assert spy_store.instances == []


async def test_search_store_is_created_and_opened_only_when_requested(
    spy_store: type[_SpySearchStore],
) -> None:
    container = Container(make_fake_settings())

    assert container.llm is not None
    assert container.embeddings is not None
    assert container.ingestion is not None
    assert spy_store.instances == []

    store = await container.search()

    assert spy_store.instances == [store]
    assert store.open_calls == 1
    assert await container.search() is store
    assert store.open_calls == 1

    await container.aclose()


async def test_orchestrator_opens_search_and_reuses_the_same_instance(
    spy_store: type[_SpySearchStore],
) -> None:
    container = Container(make_fake_settings())

    orchestrator = await container.orchestrator()

    assert isinstance(orchestrator, ResearchOrchestrator)
    assert len(spy_store.instances) == 1
    assert spy_store.instances[0].open_calls == 1
    assert await container.orchestrator() is orchestrator

    await container.aclose()
    assert spy_store.instances[0].close_calls == 1


async def test_aclose_is_idempotent_and_closes_search_once(
    spy_store: type[_SpySearchStore],
) -> None:
    container = Container(make_fake_settings())
    await container.search()
    store = spy_store.instances[0]

    await container.aclose()
    await container.aclose()

    assert store.close_calls == 1


async def test_aclose_without_use_does_not_create_search_store(
    spy_store: type[_SpySearchStore],
) -> None:
    container = Container(make_fake_settings())

    await container.aclose()
    await container.aclose()

    assert spy_store.instances == []


def test_openai_wiring_builds_http_clients_from_environment(
    monkeypatch: pytest.MonkeyPatch,
    spy_store: type[_SpySearchStore],
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "openai")
    monkeypatch.setenv("LLM_BASE_URL", "https://llm.example.test/v1")
    monkeypatch.setenv("LLM_API_KEY", "sk-test-secret")
    monkeypatch.setenv("EMBEDDING_MODEL", "text-embedding-3-large")
    monkeypatch.setenv("EMBEDDING_DIMENSIONS", "1024")
    monkeypatch.setattr(
        container_module, "OpenAICompatProvider", _RecordingChatProvider, raising=False
    )
    monkeypatch.setattr(
        container_module,
        "OpenAICompatEmbeddingProvider",
        _RecordingEmbeddingProvider,
        raising=False,
    )
    monkeypatch.setattr(
        "citeguard.infra.llm.openai_compat.OpenAICompatProvider", _RecordingChatProvider
    )
    monkeypatch.setattr(
        "citeguard.infra.llm.embeddings.OpenAICompatEmbeddingProvider",
        _RecordingEmbeddingProvider,
    )

    container = Container(Settings())

    chat = container.llm
    embeddings = container.embeddings
    assert isinstance(chat, _RecordingChatProvider)
    assert isinstance(embeddings, _RecordingEmbeddingProvider)
    assert chat.kwargs["base_url"] == "https://llm.example.test/v1"
    assert chat.kwargs["api_key"] == "sk-test-secret"
    assert embeddings.kwargs["base_url"] == "https://llm.example.test/v1"
    assert embeddings.kwargs["api_key"] == "sk-test-secret"
    assert embeddings.kwargs["model"] == "text-embedding-3-large"
    assert embeddings.kwargs["dimensions"] == 1024
    assert spy_store.instances == []


def test_invalid_llm_provider_raises_value_error(
    monkeypatch: pytest.MonkeyPatch,
    spy_store: type[_SpySearchStore],
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "bogus")

    with pytest.raises(ValueError):
        container = Container(Settings())
        _ = container.llm


def test_get_container_returns_singleton_until_reset() -> None:
    first = get_container()
    second = get_container()

    assert first is second

    reset_container()
    third = get_container()

    assert third is not first


@pytest.mark.parametrize("schema", [QueryPlan, RetrievalGrade, DraftSynthesis, VerifierBallot])
async def test_fake_llm_auto_mode_returns_valid_schema_with_empty_queue(
    schema: type[Any],
) -> None:
    provider = FakeLLMProvider(**_AUTO_KWARGS)

    first = await provider.complete_structured("fake-model", _auto_messages(), schema)
    second = await provider.complete_structured("fake-model", _auto_messages(), schema)

    assert isinstance(first.value, schema)
    assert second.value == first.value
    assert first.value.model_dump(mode="json") == second.value.model_dump(mode="json")
