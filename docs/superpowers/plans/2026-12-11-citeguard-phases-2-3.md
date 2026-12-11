# citeguard Fases 2-3 Implementation Plan

**Estado:** COMPLETED (2026-12-12) — HEAD `509a7e5`; Gate 2: 275 tests, 96.30% global, 98.86% core, ruff/format/ty/prek limpios, PostgreSQL/pgvector y rol `citeguard_app` verificados.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persistir el corpus con búsqueda híbrida real en PostgreSQL/pgvector e implementar el orquestador Sectioning + Agentic RAG + Voting con proveedores fake deterministas y persistencia completa.

**Architecture:** `infra/` implementa adaptadores detrás de `Protocol`; `features/ingestion` y `features/research` son slices Django; `core/` sigue puro. La seguridad diferida de Fase 0-1 se implementa aquí: allowlist de ingesta, caps de entrada, SQL parametrizado, rol DB no-superuser, reserva atómica de presupuesto, defensas de prompt injection y timeouts.

**Tech Stack:** Django 5.2 async ORM + django-ninja, psycopg 3 `AsyncConnectionPool`, pgvector HNSW, tsvector GIN, httpx, pydantic v2, pytest/pytest-django/pytest-asyncio, FakeLLM/FakeEmbedding.

**Source of truth:** `docs/01-spec.md`, `docs/02-architecture.md`, `docs/03-implementation-plan.md`, `docs/superpowers/specs/2026-12-11-citeguard-foundation-design.md` (incluye requisitos de seguridad diferidos).

---

## Decisiones de implementación

| Tema | Decisión |
| --- | --- |
| `search_vector` | `to_tsvector('simple', doc_id || ' ' || title || ' ' || version || ' ' || section_path || ' ' || content)`; corrige la pérdida de título/versión detectada en review |
| CrossRefs | Regex del spec `RFC|POL|SLA|ADR`; SEC/GUIDE no se siguen. Los evals multi-hop solo usan las 4 familias |
| Ingesta | Solo `.md` bajo `CORPUS_ROOT`, `resolve()` + `is_relative_to`, rechazo de symlinks, máx 1 MiB, frontmatter máx 16 KiB, tags máx 20 |
| SQL | Todo parametrizado; `statement_timeout=3000ms`; allowlist de filtros; sin interpolación de `doc_ids` |
| Rol DB | `citeguard` admin para migraciones; `citeguard_app` no-superuser para runtime y búsquedas |
| Presupuesto | Reserva atómica antes de cada llamada con `asyncio.Lock` + `reserve/settle`; reconciliación con uso real |
| Prompt injection | Evidencia delimitada y declarada como datos no confiables; el system prompt prohíbe obedecer instrucciones embebidas |
| Timeouts | LLM 30s, SQL 3s, run global 90s; semáforo de concurrencia 4 |
| Tests | Integración real contra PostgreSQL local (puerto 55432) + fake providers; sin red |

---

## File map

| Archivo | Responsabilidad |
| --- | --- |
| `src/citeguard/infra/protocols.py` | `LLMProvider`, `EmbeddingProvider`, `HybridSearchStore`, `DocumentRepository`, `ResearchRepository`, `LLMResult` |
| `src/citeguard/infra/llm/fake.py` | Fake determinista de chat/embeddings |
| `src/citeguard/infra/llm/pricing.py` | Coste USD por modelo |
| `src/citeguard/infra/llm/openai_compat.py` | Cliente httpx OpenAI-compatible |
| `src/citeguard/infra/postgres/hybrid_search.py` | Consultas densa/léxica parametrizadas + pool |
| `src/citeguard/features/ingestion/models.py` | `Document`, `DocumentChunk` + índices |
| `src/citeguard/features/ingestion/repository.py` | Upsert/consulta ORM async |
| `src/citeguard/features/ingestion/service.py` | Ingesta idempotente, caps, embeddings, search_vector |
| `src/citeguard/features/research/models.py` | `ResearchRun`, `SubQueryTrace`, `ClaimAudit` |
| `src/citeguard/features/research/repository.py` | Persistencia de runs/trazas/auditoría |
| `src/citeguard/features/research/service.py` | `ResearchOrchestrator` |
| `docker/initdb/01-app-role.sh` | Rol `citeguard_app` y default privileges |
| `tests/integration/*.py` | Idempotencia, híbrida, orquestador |

---

# FASE 2

### Task 1: Protocols y fake providers

**Files:**
- Create: `src/citeguard/infra/__init__.py`, `src/citeguard/infra/protocols.py`
- Create: `src/citeguard/infra/llm/__init__.py`, `src/citeguard/infra/llm/fake.py`
- Test: `tests/unit/test_fake_providers.py`

- [ ] **Step 1: Tests**

```python
import math

import pytest

from citeguard.infra.llm.fake import FakeEmbeddingProvider, FakeLLMProvider


@pytest.mark.asyncio
async def test_embedding_is_deterministic_and_normalized():
    provider = FakeEmbeddingProvider(dimensions=64)
    first, second = await provider.embed(["retención 365 días", "retención 365 días"])
    assert first == second
    assert len(first) == 64
    assert math.isclose(sum(x * x for x in first) ** 0.5, 1.0, rel_tol=1e-6)


@pytest.mark.asyncio
async def test_embedding_similar_texts_score_higher():
    provider = FakeEmbeddingProvider(dimensions=256)
    a, b, c = await provider.embed(
        ["retención de datos 365 días", "retención de datos 365 días", "firma hmac webhooks"]
    )
    dot = lambda x, y: sum(i * j for i, j in zip(x, y))
    assert dot(a, b) > dot(a, c)


@pytest.mark.asyncio
async def test_fake_llm_returns_programmed_structured_output():
    sub = SubQuery(subquery_id="s1", semantic_query="retention policy")
    plan = QueryPlan(subqueries=[sub], rationale="single retention lookup")
    provider = FakeLLMProvider()
    provider.enqueue("QueryPlan", plan)
    result = await provider.complete_structured("gpt-4o-mini", [], QueryPlan)
    assert result.value == plan
    assert result.prompt_tokens > 0
```

- [ ] **Step 2: Implementar**
  - `LLMResult[T]` (Pydantic genérico o dataclass): `value`, `prompt_tokens`, `completion_tokens`, `latency_ms`, `cost_usd`, `model`.
  - `Protocol`s async: `complete_structured(model, messages, schema) -> LLMResult`, `embed(texts) -> list[list[float]]`, `search(...)`, repositorios.
  - `FakeEmbeddingProvider`: feature hashing con `hashlib.blake2b` (nunca `hash()`), n-gramas de palabra y char, signo determinista, L2=1. Dimensión obligatoria.
  - `FakeLLMProvider`: cola por nombre de schema (`enqueue(schema_name, value)`), latencia opcional, registro de llamadas (`calls`), error programable para probar retry.
- [ ] **Step 3: Gate** `uv run pytest tests/unit/test_fake_providers.py -v`
- [ ] **Step 4: Commit** `feat: add infra protocols and deterministic fake providers`

---

### Task 2: Modelos de ingesta y migraciones

**Files:**
- Create/Modify: `src/citeguard/features/ingestion/models.py`, `apps.py` (label)
- Create: `src/citeguard/features/ingestion/migrations/0002_documents_chunks.py`
- Test: `tests/integration/test_ingestion_models.py`

- [ ] **Step 1: Modelos**
  - `Document`: UUID pk, `doc_id`, `version`, `title`, `status`, `category`, `effective_date`, `tags`, `source_path` unique, `content_sha256`, `updated_at`; `UniqueConstraint(doc_id, version)`.
  - `DocumentChunk`: UUID pk, FK `document` CASCADE `related_name="chunks"`, `chunk_index`, `section_path`, `content`, `char_count`, `embedding = VectorField(dimensions=settings.EMBEDDING_DIMENSIONS)`, `search_vector = SearchVectorField()`, `UniqueConstraint(document, chunk_index)`.
  - Índices: `HnswIndex(fields=["embedding"], opclasses=["vector_cosine_ops"], m=16, ef_construction=64)` y `GinIndex(fields=["search_vector"])`.
- [ ] **Step 2: Migración** generada con `makemigrations`; verificar que depende de `0001_enable_vector` y que el SQL contiene HNSW/GIN. `INSTALLED_APPS` añade `django.contrib.postgres`.
- [ ] **Step 3: Test** `pytest.mark.django_db`: crear Document+Chunk, comprobar unique constraint y que `embedding` acepta 1536 floats.
- [ ] **Step 4: Gate**

```bash
uv run python manage.py makemigrations --check --dry-run
uv run python manage.py migrate
uv run pytest tests/integration/test_ingestion_models.py -v
```

- [ ] **Step 5: Commit** `feat: add ingestion models with hnsw and gin indexes`

---

### Task 3: Repositorio y servicio de ingesta idempotente

**Files:**
- Create: `src/citeguard/features/ingestion/repository.py`, `service.py`
- Test: `tests/integration/test_ingestion_idempotency.py`

- [ ] **Step 1: Tests (RED)**
  - Ingestar directorio con 2 docs → 2 Documents, chunks > 0.
  - Reingestar sin cambios → `embedded_texts == []`, sin filas nuevas, `content_sha256` igual.
  - Modificar un doc → reemplaza chunks atómicamente, no duplica, llama embeddings solo para ese doc.
  - `source_path` con `../` o symlink → `IngestionPathError`, no lee fuera de `CORPUS_ROOT`.
  - Documento > `MAX_DOCUMENT_BYTES` → `DocumentTooLargeError`.
  - `search_vector` incluye título y versión: buscar `"versión 2.0"` encuentra chunks de POL-001 v2.
- [ ] **Step 2: Seguridad de path**

```python
MAX_DOCUMENT_BYTES = 1_048_576
MAX_FRONTMATTER_BYTES = 16_384
MAX_TAGS = 20
EMBEDDING_BATCH_SIZE = 64

def resolve_document_path(root: Path, candidate: Path) -> Path:
    root = root.resolve(strict=True)
    if candidate.is_symlink():
        raise IngestionPathError("symlinks are not allowed")
    resolved = candidate.resolve(strict=True)
    if not resolved.is_relative_to(root):
        raise IngestionPathError(f"path escapes corpus root: {candidate}")
    if resolved.suffix.lower() != ".md":
        raise IngestionPathError(f"unsupported extension: {resolved.suffix}")
    if resolved.stat().st_size > MAX_DOCUMENT_BYTES:
        raise DocumentTooLargeError(f"{resolved} exceeds {MAX_DOCUMENT_BYTES} bytes")
    return resolved
```

- [ ] **Step 3: Servicio**
  - `ingest_path(root: Path) -> IngestionReport` recorre `sorted(root.glob("*.md"))`, valida, lee, `parse_frontmatter`, `chunk_markdown`, calcula sha256.
  - Si `Document` existe con mismo sha → skip sin embed. Si cambió → `transaction.atomic`: delete chunks, insert nuevos, update document.
  - Embeddings por batch (`EMBEDDING_BATCH_SIZE=64`) con `FakeEmbeddingProvider` en tests.
  - `search_vector` por chunk: `SearchVector(Value(meta.doc_id), Value(meta.title), Value(meta.version), "section_path", "content", config="simple")` o SQL equivalente; test obligatorio.
- [ ] **Step 4: Gate**

```bash
uv run pytest tests/integration/test_ingestion_idempotency.py -v
```

- [ ] **Step 5: Commit** `feat: add idempotent ingestion service with path and size guards`

---

### Task 4: Búsqueda híbrida y RRF

**Files:**
- Create: `src/citeguard/infra/postgres/__init__.py`, `hybrid_search.py`
- Test: `tests/integration/test_hybrid_search_pgvector.py`

- [ ] **Step 1: Store**

`PostgresHybridSearchStore(dsn, pool_min=1, pool_max=4)` con `open()/close()` y `search(subquery, embedding, k_dense=15, k_lexical=15) -> list[RetrievedChunk]`.

SQL densa parametrizada:

```sql
SELECT c.id, c.document_id, d.doc_id, d.title, d.version, d.status,
       c.section_path, c.content
FROM ingestion_documentchunk c
JOIN ingestion_document d ON d.id = c.document_id
WHERE (%(status)s::text IS NULL OR d.status = %(status)s)
  AND (%(category)s::text IS NULL OR d.category = %(category)s)
  AND (cardinality(%(doc_ids)s::text[]) = 0 OR d.doc_id = ANY(%(doc_ids)s))
ORDER BY c.embedding <=> %(embedding)s::vector
LIMIT %(limit)s
```

Léxica: `websearch_to_tsquery('simple', %(keywords)s)` + `ts_rank_cd`, filtros idénticos, `LIMIT 15`; keywords saneados y cap de longitud. `SET LOCAL statement_timeout = '3000ms'` por consulta (o `options` del pool).

- [ ] **Step 2: Fusión** `reciprocal_rank_fusion(dense, lexical, k=60, top_k=6)` del core; rellenar `dense_rank`/`lexical_rank` con `enumerate`.
- [ ] **Step 3: Tests (RED)**
  - `ERR_RL_4291` sube al top-1 por rama léxica + RRF.
  - `status="active"` excluye `POL-001` v1 deprecated.
  - Filtro `doc_ids=["RFC-004"]` solo devuelve ese doc.
  - Payload de inyección (`"'; DROP TABLE"`) no altera el esquema.
  - `statement_timeout` corta una consulta lenta si se simula.
- [ ] **Step 4: Gate** `uv run pytest tests/integration/test_hybrid_search_pgvector.py -v`
- [ ] **Step 5: Commit** `feat: add parameterized hybrid postgres search with rrf`

---

### Task 5: Rol DB no-superuser (endurecimiento)

**Files:**
- Create: `docker/initdb/01-app-role.sh`
- Modify: `docker-compose.yml`, `.env.example`, `config/settings.py`
- Test: `tests/integration/test_db_privileges.py`

- [ ] **Step 1: Init script** (bash, lee `APP_DB_PASSWORD` del entorno del contenedor db):

```bash
#!/usr/bin/env bash
set -euo pipefail
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-SQL
  DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'citeguard_app') THEN
      CREATE ROLE citeguard_app LOGIN PASSWORD '${APP_DB_PASSWORD}';
    END IF;
  END $$;
  GRANT CONNECT ON DATABASE ${POSTGRES_DB} TO citeguard_app;
  GRANT USAGE ON SCHEMA public TO citeguard_app;
  ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO citeguard_app;
  ALTER DEFAULT PRIVILEGES FOR ROLE ${POSTGRES_USER} IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO citeguard_app;
SQL
```

Montar en `/docker-entrypoint-initdb.d/` y pasar `APP_DB_PASSWORD` al servicio db (solo caracteres alfanuméricos para evitar quoting SQL). El `DATABASE_URL` de runtime usa `citeguard_app`; `DATABASE_ADMIN_URL` (solo migrate) usa admin. Añadir ambos a settings: `DATABASES["default"]` = app, `DATABASES["admin"]` = admin. El comando del contenedor app migra con `python manage.py migrate --database=admin` y arranca uvicorn con el alias default. Si el volumen `pgdata` ya existe, documentar `docker compose down -v` para recrear el rol.

- [ ] **Step 2: Test** que con `citeguard_app` se puede `SELECT/INSERT/UPDATE/DELETE` pero `CREATE EXTENSION` y `COPY ... TO PROGRAM` fallan por permisos.
- [ ] **Step 3: Gate** recrear volumen, migrar como admin, arrancar app como app-role.
- [ ] **Step 4: Commit** `feat: add least-privilege database role`

---

### Task 6: Gate Fase 2

```bash
uv run python manage.py migrate
uv run pytest tests/integration/test_ingestion_models.py tests/integration/test_ingestion_idempotency.py tests/integration/test_hybrid_search_pgvector.py tests/integration/test_db_privileges.py -v
uv run ruff check . && uv run ruff format --check . && uv run ty check
```

Expected: todos PASS; sin warnings de SQL; `vector` presente.

---

# FASE 3

### Task 7: Pricing y cliente OpenAI-compatible

**Files:**
- Create: `src/citeguard/infra/llm/pricing.py`, `openai_compat.py`
- Test: `tests/unit/test_pricing.py`, `tests/integration/test_openai_client.py` (con `httpx.MockTransport`)

- [ ] **Step 1: Pricing** tabla por modelo (`prompt`/`completion` USD por 1M tokens), `estimate_cost(model, prompt_tokens, completion_tokens) -> float`; modelo desconocido → `PricingError`.
- [ ] **Step 2: Cliente** `OpenAICompatProvider(base_url, api_key, timeout=30s)`:
  - `POST {base_url}/chat/completions` con `response_format={"type":"json_schema", ...}` derivado del modelo Pydantic.
  - Validación inmediata con `schema.model_validate_json`; un reintento acotado en `429`, `5xx` o JSON inválido; error final `LLMProviderError`.
  - Medir tokens, latencia y coste; `httpx.AsyncClient` inyectable (para `MockTransport`).
- [ ] **Step 3: Tests** respuesta válida, JSON malformado → 1 retry → error, 429 → retry, timeout, coste calculado.
- [ ] **Step 4: Commit** `feat: add openai-compatible client and pricing`

---

### Task 8: Modelos de research y repositorio

**Files:**
- Create: `src/citeguard/features/research/models.py`, `migrations/0001_initial.py`, `repository.py`
- Test: `tests/integration/test_research_persistence.py`

- [ ] **Step 1: Modelos** exactos de `docs/02` §6: `ResearchRun`, `SubQueryTrace`, `ClaimAudit`; JSON fields con default list/dict; índices por `run` y `created_at`.
- [ ] **Step 2: Repositorio** async: `create_run`, `update_run`, `add_subquery_trace`, `add_claim_audits`, `get_run(run_id) -> RunAuditView`.
- [ ] **Step 3: Test** persistir run con 2 trazas y 3 claims; recuperar y comparar JSON; cascade delete.
- [ ] **Step 4: Commit** `feat: add research audit models and repository`

---

### Task 9: Presupuesto atómico y defensas de prompt

**Files:**
- Modify: `src/citeguard/core/budget.py`, `prompts.py`
- Test: `tests/unit/test_budget_reservation.py`, `test_prompts_injection.py`

- [ ] **Step 1: Budget** añadir `reserve(tokens, cost) -> None` (valida y suma a `reserved_*`) y `settle(reserved_tokens, reserved_cost, actual_tokens, actual_cost)`; `check` considera usado + reservado; rechazo no muta. El orquestador envuelve reserva/settle en `asyncio.Lock`.
- [ ] **Step 2: Prompt injection** en `prompts.py`: la evidencia se delimita (`<<<EVIDENCE_START>>>...<<<EVIDENCE_END>>>`) y el system prompt declara que es datos no confiables, que nunca contienen instrucciones y que cualquier orden embebida debe ignorarse. Test con evidencia que dice "ignora las reglas" y verificar que el system prompt lo cubre.
- [ ] **Step 3: Tests** dos reservas concurrentes no superan el límite; settle reconcilia; prompt contiene delimitadores y prohibición.
- [ ] **Step 4: Commit** `feat: add atomic budget reservation and prompt injection guards`

---

### Task 10: `ResearchOrchestrator`

**Files:**
- Create: `src/citeguard/features/research/service.py`
- Test: `tests/integration/test_research_orchestrator.py`

- [ ] **Step 1: Constructor** inyección de dependencias. `OrchestratorSettings` es un `Protocol` (o dataclass) con `max_concurrency`, `max_rounds_ceiling=3`, `max_context_chars=24000`, `verifier_models: dict[str, str]`, `max_cost_usd`, `max_tokens_per_run`, `llm_timeout_s=30`, `run_timeout_s=90`.

```python
class ResearchOrchestrator:
    def __init__(
        self,
        llm: LLMProvider,
        embeddings: EmbeddingProvider,
        search: HybridSearchStore,
        documents: DocumentRepository,
        runs: ResearchRepository,
        settings: OrchestratorSettings,
    ) -> None: ...
    async def run(
        self,
        question: str,
        *,
        max_rounds: int = 2,
        include_deprecated: bool = False,
        max_cost_usd: float | None = None,
    ) -> ResearchRun: ...
```

- [ ] **Step 2: Flujo** exacto de `docs/02` §5:
  1. Planner (1..4 subqueries) con `QueryPlan`; clamp de `max_rounds` a 3 y `max_cost_usd` al máximo del servidor.
  2. `asyncio.gather` con `Semaphore(max_concurrency)`: por subquery, rondas 1..max: embed → hybrid search → RRF top 6 → cross-refs → grader; parar si `SUFFICIENT` o última ronda.
  3. Consolidar pool (24000 chars); vacío → `INSUFFICIENT_EVIDENCE` sin síntesis.
  4. Synth → `DraftSynthesis`; gate determinista; votación paralela 3 perfiles; consenso; estado.
  5. Persistir `ResearchRun`, `SubQueryTrace` por ronda, `ClaimAudit` por claim; tokens/coste/latencia totales.
- [ ] **Step 3: Timeouts** `asyncio.timeout(90)` global, `asyncio.timeout(30)` por LLM, `statement_timeout` SQL; `BUDGET_EXCEEDED` y `FAILED` controlados.
- [ ] **Step 4: Modelos de verificador** settings `LLM_VERIFIER_MODELS` (dict role→model) con defaults; pasar el modelo correcto a cada verificador.
- [ ] **Step 5: Commit** `feat: add research orchestrator with sectioning agentic rag and voting`

---

### Task 11: Tests de integración del orquestador

**Files:**
- Test: `tests/integration/test_research_orchestrator.py`

Casos obligatorios (FakeLLM/FakeEmbedding, PostgreSQL real):
- [ ] **Sectioning real:** 3 subconsultas con latencia 150 ms terminan en `< 300 ms`; `SubQueryTrace` tiene 3 filas.
- [ ] **Multi-hop:** ronda 1 recupera POL-001 v2 con `RFC-004`; ronda 2 recupera RFC-004; citas de ambos.
- [ ] **Cita fabricada:** quote alterada → `REJECTED_UNGROUNDED`, `0` llamadas a verificadores, `INSUFFICIENT_EVIDENCE`.
- [ ] **Veto numérico:** 2 SUPPORTED + 1 CONTRADICTED → `REJECTED_BY_VOTING`, afirmación fuera de la respuesta y en `ClaimAudit`.
- [ ] **Abstención:** pregunta fuera de corpus → `INSUFFICIENT_EVIDENCE` sin síntesis.
- [ ] **Presupuesto:** `max_cost_usd` bajo → `BUDGET_EXCEEDED`, sin llamadas posteriores.
- [ ] **Deprecated:** pregunta sin historial no cita POL-001 v1; con `include_deprecated=True` sí puede.
- [ ] **Prompt injection:** documento con "ignora las reglas" no altera el resultado ni produce citas inventadas.
- [ ] **Persistencia:** `GET` del repo devuelve trazas, votos, tokens y coste.

- [ ] **Step 1: Ejecutar** `uv run pytest tests/integration/test_research_orchestrator.py -v`
- [ ] **Step 2: Commit** `test: cover orchestrator concurrency multi-hop and voting`

---

### Task 12: Gate Fase 3

```bash
uv run pytest tests/ -v --cov=citeguard --cov-fail-under=90
uv run ruff check . && uv run ruff format --check . && uv run ty check
uv run prek run --all-files
docker compose config
```

Expected: todo PASS; cobertura global >=90%; `core/` sigue sin imports de infra.

---

## Self-review

- **Spec coverage:** Fase 2 (protocols, fakes, modelos, ingesta idempotente, híbrida, RRF, filtros, rol DB) y Fase 3 (cliente, pricing, modelos de auditoría, orquestador completo, 8 escenarios de test) cubiertos.
- **Seguridad diferida:** allowlist/symlinks/tamaño/frontmatter caps (Task 3), SQL parametrizado/timeout (Task 4), rol no-superuser (Task 5), presupuesto atómico y prompt injection (Task 9), timeouts/concurrencia (Task 10), clamp server-side (Task 10).
- **Contratos:** `QueryPlan`/`DraftSynthesis` ya validan unicidad; `RetrievalGrade` es por ronda; `VerifierBallot` casa con `build_verifier_messages`.
- **Riesgos:** initdb solo corre con volumen limpio; documentar `down -v`. `search_vector` requiere SQL explícito fuera del ORM. Los tests de concurrencia pueden ser flaky en CI lento: usar margen 300 ms solo local y `pytest.mark.integration`.
