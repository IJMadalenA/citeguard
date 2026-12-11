# Arquitectura del Sistema: `citeguard`

## 1. Stack tecnológico
- **Lenguaje:** Python 3.13+
- **Gestión de entorno y paquetes:** `uv`
- **Linting, formato y tipado estático:** `ruff` y `ty`
- **Pre-commit hooks:** `prek`
- **Framework API y ORM:** Django 5.2+ + `django-ninja` (endpoints `async def` + Pydantic v2)
- **Base de datos única (relacional + vectorial + full-text):** PostgreSQL 17 (`pgvector/pgvector:pg17`) con extensión `vector`
- **Acceso a PostgreSQL:** Django ORM + `pgvector.django` para migraciones y persistencia; `psycopg[binary,pool]` (`AsyncConnectionPool`) para consultas híbridas concurrentes de baja latencia
- **Configuración y contratos:** `pydantic` v2 + `pydantic-settings`
- **Cliente LLM / Embeddings:** `httpx.AsyncClient` detrás de interfaces `Protocol` (sin frameworks externos)
- **CLI:** `typer`
- **Contenedores:** Docker + Docker Compose

---

## 2. Principios arquitectónicos (VSA + FCIS)

- **Functional Core (`src/citeguard/core/`):** 100 % puro, síncrono y sin I/O:
  - `contracts.py`: DTOs Pydantic inmutables (`frozen=True, extra="forbid"`).
  - `chunker.py`: parseo de *frontmatter* YAML, `sha256` y chunking estructural de Markdown (preserva `section_path`, tablas y bloques cercados ```` ``` ````).
  - `rrf.py`: fusión determinista *Reciprocal Rank Fusion*, deduplicación de `EvidencePool` y recorte por `max_context_chars`.
  - `cross_refs.py`: extracción determinista de identificadores de documento (`RFC-XXX`, `POL-XXX`, `SLA-XXX`, `ADR-XXX`).
  - `citation_verifier.py`: normalización estricta de espacios y validación exacta de `chunk_id` + `verbatim_quote`.
  - `voting_rules.py`: cálculo de consenso, filtrado de afirmaciones y determinación de `ResearchStatus`.
  - `budget.py`: control de tokens y coste acumulado thread/async-safe.
  - `prompts.py`: constructores puros de mensajes para Planner, Grader, Synthesizer y los 3 perfiles de Verifier.
- **Imperative Shell (`src/citeguard/infra/` y `src/citeguard/features/`):**
  - Adaptadores asíncronos detrás de `Protocol`: `LLMProvider`, `EmbeddingProvider`, `HybridSearchStore`, `DocumentRepository`, `ResearchRepository`.
  - Slices verticales independientes: `ingestion`, `research`, `health`.

Regla de dependencias:
`features/` -> `core/` y `infra/protocols.py`.
`core/` -> **cero importaciones** de Django, `psycopg`, `httpx` o `asyncio`.

---

## 3. Estructura de directorios

```text
citeguard/
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── uv.lock
├── .prek.toml
├── README.md
├── docs/
│   ├── 01-spec.md
│   ├── 02-architecture.md
│   ├── 03-implementation-plan.md
│   └── adr/
│       ├── 001-postgresql-single-engine-hybrid-rag.md
│       ├── 002-deterministic-quote-gate-before-voting.md
│       └── 003-heterogeneous-verifier-profiles.md
├── corpus/                              # 18+ docs Markdown técnicos interconectados
│   ├── RFC-001-auth-tokens.md
│   ├── RFC-002-rate-limiting.md
│   ├── RFC-003-webhook-signing.md
│   ├── RFC-004-encryption-at-rest.md
│   ├── POL-001-data-retention-v1.md     # status: deprecated
│   ├── POL-001-data-retention-v2.md     # status: active (cita RFC-004 y SLA-002)
│   └── ...
├── evals/
│   ├── dataset/
│   │   └── benchmark_questions.json     # 20+ casos etiquetados
│   ├── metrics.py                       # Recall@K, MRR, CitationIntegrity, AbstentionAccuracy
│   ├── runner.py                        # Ejecutor reproducible con reporte JSON + Markdown
│   └── reports/
├── src/
│   └── citeguard/
│       ├── config/
│       │   ├── settings.py
│       │   ├── urls.py
│       │   └── env.py
│       ├── core/                        # FUNCTIONAL CORE (100% puro, sin I/O)
│       │   ├── contracts.py
│       │   ├── chunker.py
│       │   ├── rrf.py
│       │   ├── cross_refs.py
│       │   ├── citation_verifier.py
│       │   ├── voting_rules.py
│       │   ├── budget.py
│       │   └── prompts.py
│       ├── infra/                       # IMPERATIVE SHELL (Adaptadores)
│       │   ├── protocols.py
│       │   ├── llm/
│       │   │   ├── openai_compat.py     # Chat estructurado + Embeddings vía httpx.AsyncClient
│       │   │   ├── pricing.py
│       │   │   └── fake.py              # FakeLLMProvider + FakeEmbeddingProvider (feature hashing)
│       │   ├── postgres/
│       │   │   └── hybrid_search.py     # Consultas pgvector + tsvector con psycopg AsyncConnectionPool
│       │   └── telemetry/
│       │       └── logging.py
│       ├── features/                    # VERTICAL SLICES
│       │   ├── ingestion/
│       │   │   ├── models.py            # Document, DocumentChunk (VectorField + SearchVectorField)
│       │   │   ├── migrations/
│       │   │   ├── repository.py
│       │   │   ├── service.py           # Ingestión idempotente por sha256 + batch embeddings
│       │   │   └── api.py               # GET /api/v1/documents, POST /api/v1/documents/ingest
│       │   ├── research/
│       │   │   ├── models.py            # ResearchRun, SubQueryTrace, ClaimAudit
│       │   │   ├── migrations/
│       │   │   ├── repository.py
│       │   │   ├── service.py           # Orquestador Sectioning + Agentic RAG + Voting
│       │   │   ├── api.py               # POST /api/v1/research, GET /api/v1/research/{run_id}
│       │   │   └── schemas.py
│       │   └── health/
│       │       └── api.py
│       └── cli/
│           └── main.py                  # Comandos Typer: ingest, ask, search, eval
└── tests/
    ├── conftest.py
    ├── unit/
    │   ├── test_chunker.py
    │   ├── test_rrf.py
    │   ├── test_cross_refs.py
    │   ├── test_citation_verifier.py
    │   ├── test_voting_rules.py
    │   └── test_budget.py
    └── integration/
        ├── test_ingestion_idempotency.py
        ├── test_hybrid_search_pgvector.py
        ├── test_research_orchestrator.py
        └── test_api_research.py
```

---

## 4. Contratos de datos estrictos (`core/contracts.py`)

```python
from enum import StrEnum
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class DocumentStatus(StrEnum):
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    DRAFT = "draft"


class CoverageLevel(StrEnum):
    SUFFICIENT = "sufficient"
    PARTIAL = "partial"
    INSUFFICIENT = "insufficient"


class VoteVerdict(StrEnum):
    SUPPORTED = "supported"
    UNSUPPORTED = "unsupported"
    CONTRADICTED = "contradicted"


class ClaimStatus(StrEnum):
    VERIFIED = "verified"
    REJECTED_UNGROUNDED = "rejected_ungrounded"
    REJECTED_BY_VOTING = "rejected_by_voting"


class ResearchStatus(StrEnum):
    ANSWERED = "answered"
    PARTIAL_ANSWER = "partial_answer"
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    BUDGET_EXCEEDED = "budget_exceeded"
    FAILED = "failed"


class SearchFilters(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    doc_status: DocumentStatus | None = DocumentStatus.ACTIVE
    category: str | None = None
    doc_ids: list[str] = Field(default_factory=list)


class SubQuery(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    subquery_id: str = Field(min_length=2, max_length=16)
    semantic_query: str = Field(min_length=5, max_length=400)
    lexical_keywords: list[str] = Field(default_factory=list, max_length=10)
    filters: SearchFilters = Field(default_factory=SearchFilters)


class QueryPlan(BaseModel):
    """Salida estructurada del Planner (Sectioning)."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    subqueries: list[SubQuery] = Field(min_length=1, max_length=4)
    rationale: str = Field(min_length=10, max_length=500)


class RetrievedChunk(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_id: UUID
    doc_id: str
    title: str
    version: str
    status: DocumentStatus
    section_path: str
    content: str
    dense_rank: int | None = None
    lexical_rank: int | None = None
    rrf_score: float = Field(ge=0.0)


class RetrievalGrade(BaseModel):
    """Salida estructurada del Grader por ronda de Agentic RAG."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    relevant_chunk_ids: list[UUID] = Field(default_factory=list)
    coverage: CoverageLevel
    missing_information: str = Field(default="", max_length=400)
    refined_semantic_query: str | None = None
    refined_lexical_keywords: list[str] = Field(default_factory=list, max_length=10)
    follow_doc_ids: list[str] = Field(default_factory=list, max_length=3)


class CitationRef(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_id: UUID
    verbatim_quote: str = Field(min_length=15, max_length=600)


class AttributedClaim(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str = Field(min_length=2, max_length=16)
    statement: str = Field(min_length=10, max_length=1000)
    citations: list[CitationRef] = Field(min_length=1, max_length=3)


class DraftSynthesis(BaseModel):
    """Salida estructurada del Synthesizer."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    claims: list[AttributedClaim] = Field(default_factory=list, max_length=15)
    unanswered_aspects: list[str] = Field(default_factory=list, max_length=10)


class ClaimVote(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str
    verdict: VoteVerdict
    reason: str = Field(min_length=5, max_length=400)


class VerifierBallot(BaseModel):
    """Salida estructurada de cada miembro del panel de Voting."""
    model_config = ConfigDict(frozen=True, extra="forbid")

    votes: list[ClaimVote]


class AuditedClaim(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claim_id: str
    statement: str
    status: ClaimStatus
    valid_citations: list[CitationRef] = Field(default_factory=list)
    fabricated_citations: list[CitationRef] = Field(default_factory=list)
    votes: list[tuple[str, ClaimVote]] = Field(default_factory=list)
```

---

## 5. Flujo de ejecución y concurrencia (`ResearchOrchestrator`)

```text
[USER QUESTION]
      │
      ▼
1. QUERY_PLANNER (LLM -> 1..4 SubQueries)
      │
      ▼
2. PARALLEL SECTIONING (asyncio.gather + Semaphore(4))
   Para cada SubQuery en paralelo:
   ┌────────────────────────────────────────────────────────────┐
   │ Ronda r = 1 .. max_retrieval_rounds (check presupuesto)    │
   │  2a. Embed(semantic_query)                                 │
   │  2b. HybridSearch(pgvector HNSW + tsvector GIN + filters)  │
   │  2c. RRF fusion (top 6) + regex CrossRefDetector           │
   │  2d. LLM_GRADER -> relevant_chunk_ids + coverage + refine  │
   │  2e. Si SUFFICIENT o r == max_rounds -> terminar subconsulta│
   │      Si no -> nueva ronda con query refinada + follow_doc  │
   └────────────────────────────────────────────────────────────┘
      │
      ▼
3. EVIDENCE_POOL_CONSOLIDATION (deduplicación + límite 24k chars)
      ├── 0 fragmentos relevantes ─────────────────────────────► [INSUFFICIENT_EVIDENCE]
      ▼
4. ATTRIBUTED_SYNTHESIS (LLM principal -> DraftSynthesis)
      ├── 0 afirmaciones generadas ────────────────────────────► [INSUFFICIENT_EVIDENCE]
      ▼
5. DETERMINISTIC_QUOTE_GATE (código puro, 0 tokens)
   Valida existencia de chunk_id + subcadena literal normalizada
      ├── Todas rechazadas como UNGROUNDED ────────────────────► [INSUFFICIENT_EVIDENCE]
      ▼
6. PARALLEL VOTING PANEL (asyncio.gather sobre 3 perfiles heterogéneos)
   ├── Verifier 1: strict_entailment
   ├── Verifier 2: numeric_scope_auditor
   └── Verifier 3: adversarial_skeptic
      │
      ▼
7. CONSENSUS_RESOLUTION (voting_rules.py puro)
   >= 2 SUPPORTED AND 0 CONTRADICTED -> VERIFIED
   Resuelve estado final: [ANSWERED | PARTIAL_ANSWER | INSUFFICIENT_EVIDENCE]
```

---

## 6. Esquema PostgreSQL (`pgvector` + `tsvector` + Auditoría)

### Tablas de conocimiento (`features/ingestion/models.py`)
- **`Document`**
  - `id`: `UUIDField(primary_key=True)`
  - `doc_id`: `CharField(max_length=64, db_index=True)` (ej. `POL-001`)
  - `version`: `CharField(max_length=32)` (ej. `2.0`)
  - `title`: `CharField(max_length=255)`
  - `status`: `CharField(max_length=16, db_index=True)` (`active` | `deprecated` | `draft`)
  - `category`: `CharField(max_length=64, db_index=True)`
  - `effective_date`: `DateField(null=True)`
  - `tags`: `JSONField(default=list)`
  - `source_path`: `CharField(max_length=512, unique=True)`
  - `content_sha256`: `CharField(max_length=64)`
  - `updated_at`: `DateTimeField(auto_now=True)`
  - Restricción única compuesta: `(doc_id, version)`.

- **`DocumentChunk`**
  - `id`: `UUIDField(primary_key=True)`
  - `document`: `ForeignKey(Document, on_delete=CASCADE, related_name="chunks")`
  - `chunk_index`: `PositiveIntegerField`
  - `section_path`: `CharField(max_length=512)` (ej. `POL-001 > Retención > Excepciones legales`)
  - `content`: `TextField`
  - `char_count`: `PositiveIntegerField`
  - `embedding`: `VectorField(dimensions=1536)` (dimensión parametrizable vía setting `EMBEDDING_DIMENSIONS`, consistente en BD y proveedor)
  - `search_vector`: `SearchVectorField` (generado/actualizado en ingesta con `to_tsvector('simple', coalesce(section_path, '') || ' ' || content)`)
  - Índices obligatorios en migración:
    - `HnswIndex(fields=["embedding"], opclasses=["vector_cosine_ops"], m=16, ef_construction=64)`
    - `GinIndex(fields=["search_vector"])`

### Tablas de trazabilidad (`features/research/models.py`)
- **`ResearchRun`**: `id`, `question`, `status`, `verified_claims` (JSON), `rejected_claims` (JSON), `unanswered_aspects` (JSON), `evidence_chunk_ids` (JSON), `total_prompt_tokens`, `total_completion_tokens`, `estimated_cost_usd`, `total_latency_ms`, `created_at`.
- **`SubQueryTrace`**: `id`, `run` (FK), `subquery_id`, `round_number`, `semantic_query`, `lexical_keywords`, `filters`, `retrieved_chunk_ids`, `relevant_chunk_ids`, `detected_cross_refs`, `coverage`, `latency_ms`.
- **`ClaimAudit`**: `id`, `run` (FK), `claim_id`, `statement`, `status`, `valid_citations` (JSON), `fabricated_citations` (JSON), `votes` (JSON).

---

## 7. Contratos HTTP (Django-Ninja)

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Verifica PostgreSQL y presencia de extensión `vector`. |
| `POST` | `/api/v1/documents/ingest` | Ingesta un directorio o documento Markdown con idempotencia por `sha256`. |
| `GET` | `/api/v1/documents` | Lista documentos indexados filtrables por `status` y `category`. |
| `POST` | `/api/v1/research` | Ejecuta investigación (`question`, `max_retrieval_rounds`, `include_deprecated`, `max_cost_usd`). Devuelve `run_id`, estado, afirmaciones verificadas con citas y aspectos sin respuesta. |
| `GET` | `/api/v1/research/{run_id}` | Traza completa de auditoría (subconsultas, rondas, fragmentos, citas descartadas y votos de cada verificador). |