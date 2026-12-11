# citeguard — Design: fundación (Fases 0-1)

**Fecha:** 2026-12-11
**Estado:** aprobado por el usuario
**Fuente de verdad:** `docs/01-spec.md`, `docs/02-architecture.md`, `docs/03-implementation-plan.md` (copiados verbatim de los specs originales). Este documento no los reemplaza; fija decisiones y el alcance de la primera entrega.

## 1. Objetivo

Arrancar `citeguard` desde cero y entregar una base verificable:

- **Fase 0:** repo reproducible con `uv`, Docker Compose + PostgreSQL 17 + `pgvector`, lint/format/tipado, pre-commit y un corpus técnico propio de 18 documentos.
- **Fase 1:** Functional Core puro (`src/citeguard/core/`) con contratos Pydantic, chunking estructural, RRF, referencias cruzadas, verificación literal de citas, reglas de votación, presupuesto y prompts; cobertura `>= 95%` y cero errores de `ruff`/`ty`.

Fases 2-5 (ingesta real, orquestador, API/CLI, evals) quedan fuera de esta entrega y se planificarán por separado.

## 2. Decisiones

| Decisión | Valor | Motivo |
| --- | --- | --- |
| Specs | Adoptar los 3 documentos como canónicos, sin reescritura | Evita duplicar diseño ya validado |
| Alcance de la entrega | Fases 0-1 | Base determinista antes de infra LLM |
| Estrategia | Spec-driven por fases con gate y commit | Trazabilidad y reversibilidad |
| Python | 3.13+ vía `uv` | Requisito del plan; el sistema tiene 3.12 |
| Proveedor LLM/embeddings | OpenAI-compatible por env | Configurable (OpenAI, OpenRouter, vLLM, Ollama) |
| Corpus | Autoría propia, dominio ficticio AegisCloud, 18 docs | Ejercita léxico, versiones, referencias y tablas |
| Layout | `src/citeguard/` según arquitectura | VSA + FCIS, `core/` sin I/O |
| Base de datos | PostgreSQL 17 + `pgvector` en Docker | Motor único relacional/vectorial/full-text |

## 3. Fase 0 — Bootstrap, entorno y corpus

### Componentes

- `pyproject.toml`: proyecto `citeguard`, `requires-python >= 3.13`, dependencias de runtime (`django`, `django-ninja`, `psycopg[binary,pool]`, `pgvector`, `pydantic`, `pydantic-settings`, `httpx`, `pyyaml`, `typer`) y grupo `dev` (`pytest`, `pytest-django`, `pytest-asyncio`, `pytest-cov`, `ruff`, `ty`, `prek`). Config de `ruff` (line-length 100, target py313) y `pytest` (`pythonpath=["src"]`, `DJANGO_SETTINGS_MODULE`).
- `manage.py` + `src/citeguard/config/`: `settings.py` (DB desde `DATABASE_URL`, `INSTALLED_APPS`, `EMBEDDING_DIMENSIONS`, configuración LLM), `urls.py`, `asgi.py`.
- `docker-compose.yml`: servicio `db` (`pgvector/pgvector:pg17`, healthcheck) y `app` (imagen uv + uvicorn). Credenciales/puerto desde `.env`; `.env.example` documenta todas las variables.
- `Dockerfile`: multi-stage con `uv sync --frozen` y entrypoint uvicorn.
- Migración inicial que ejecuta `CREATE EXTENSION IF NOT EXISTS vector;` antes de crear tablas.
- `prek.toml`: hooks de `ruff check`, `ruff format --check`, `ty check`.
- `.gitignore`: `.env`, `.venv`, `__pycache__`, `.pytest_cache`, `.ruff_cache`, reportes de cobertura, `evals/reports/`.

### Corpus (18 docs, `corpus/`)

Frontmatter YAML obligatorio: `doc_id`, `title`, `version`, `status`, `effective_date`, `category`, `tags`.

| Grupo | Docs | Función que ejercita |
| --- | --- | --- |
| RFC | `RFC-001` auth tokens, `RFC-002` rate limiting, `RFC-003` webhook signing, `RFC-004` encryption at rest, `RFC-005` audit logging, `RFC-006` key rotation | Códigos exactos, cabeceras, cifras (`tsvector`) |
| Políticas | `POL-001` v1 (deprecated, 90 días) / v2 (active, 365 días), `POL-002` v1/v2 | Filtros `status` y versionado |
| SLA | `SLA-001`, `SLA-002` | Plazos, tablas por región |
| ADR | `ADR-001`, `ADR-002`, `ADR-003` | Decisiones y referencias cruzadas |
| Seguridad/guía | `SEC-001`, `SEC-002`, `GUIDE-001` | Excepciones y matices numéricos |

Requisitos de contenido: al menos 4 referencias cruzadas explícitas entre `doc_id`; tablas con límites por región/tier; excepciones y salvedades; códigos de error y cabeceras exactas; sin lorem ipsum.

Aclaración de retención: los datos de sistemas activos se conservan como máximo **30 días** desde la baja verificada, conforme a SLA-002. Las copias de seguridad cifradas se conservan **365 días** en `us-east`/`eu-west` y **180 días** en `ap-south`, contados desde la creación de cada copia. **Errata:** `docs/03-implementation-plan.md` línea 17 menciona "365 días" sin este matiz; prevalece esta aclaración.

### Gate Fase 0

```bash
docker compose up -d db
docker compose exec db psql -U citeguard -d citeguard -c "SELECT extname FROM pg_extension WHERE extname = 'vector';"
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

Commit al pasar el gate.

## 4. Fase 1 — Functional Core puro

`src/citeguard/core/` no importa Django, `psycopg`, `httpx` ni `asyncio`.

### Módulos y contratos

- `contracts.py`: `DocumentStatus`, `CoverageLevel`, `VoteVerdict`, `ClaimStatus`, `ResearchStatus` (StrEnum) y modelos `frozen=True, extra="forbid"`: `SearchFilters`, `SubQuery`, `QueryPlan`, `RetrievedChunk`, `RetrievalGrade`, `CitationRef`, `AttributedClaim`, `DraftSynthesis`, `ClaimVote`, `VerifierBallot`, `AuditedClaim`. Campos y límites exactos de `02-architecture.md` §4. Extensiones mínimas: `ClaimStatus.PENDING_VOTING` (estado entre compuerta y panel), `DocumentMeta` y `ChunkDraft` para el chunker.
- `chunker.py`: `parse_frontmatter(text) -> tuple[DocumentMeta, str]` validando campos obligatorios; `chunk_markdown(text, doc_id, target_chars=1100, overlap_chars=150) -> list[ChunkDraft]` con `section_path` jerárquico, sin partir tablas ni bloques cercados; `sha256_text`.
- `rrf.py`: `reciprocal_rank_fusion(dense_hits, lexical_hits, k=60, top_k=6) -> list[RetrievedChunk]`; `consolidate_evidence_pool(per_subquery_chunks, max_chars=24000) -> list[RetrievedChunk]` deduplicando por `chunk_id` y ordenando por score acumulado.
- `cross_refs.py`: `extract_cross_references(text, exclude_doc_ids) -> list[str]` con regex `\b(?:RFC|POL|SLA|ADR)-\d{3}\b`, orden estable y sin duplicados.
- `citation_verifier.py`: `normalize_whitespace(text) -> str` (`" ".join(text.split())`); `verify_literal_citations(claims, pool_by_id) -> list[AuditedClaim]`; cita válida exige `chunk_id` en el pool, `len(verbatim_quote) >= 15` y subcadena exacta tras normalizar espacios. Afirmaciones con al menos una cita válida pasan a `PENDING_VOTING`; sin citas válidas a `REJECTED_UNGROUNDED`; las citas inválidas se registran en `fabricated_citations`.
- `voting_rules.py`: `resolve_voting_consensus(claims_after_gate, ballots_by_role, min_support=2) -> list[AuditedClaim]` (>= 2 `SUPPORTED` y 0 `CONTRADICTED`); `resolve_research_status(...) -> ResearchStatus` con `ANSWERED` / `PARTIAL_ANSWER` / `INSUFFICIENT_EVIDENCE`.
- `budget.py`: `BudgetTracker` con `max_tokens`, `max_cost_usd`; `check()` lanza `BudgetExceededError`; `record_usage(...)`; estado acumulado determinista.
- `prompts.py`: constructores puros de mensajes para Planner, Grader, Synthesizer y los 3 verificadores (`strict_entailment`, `numeric_scope_auditor`, `adversarial_skeptic`), con perfiles diferenciados.

### Casos límite obligatorios

- Cita con una palabra alterada: rechazada.
- Cita con saltos de línea/espacios distintos pero texto idéntico: aceptada.
- Cita menor a 15 caracteres: rechazada.
- Consenso 2 `SUPPORTED` + 1 `CONTRADICTED`: rechazado.
- Consenso 2 `SUPPORTED` + 1 `UNSUPPORTED`: verificado.
- Tabla o bloque de código nunca partido entre chunks.
- Empate de ranks RRF: orden estable y determinista.
- Presupuesto agotado: excepción tipada, sin mutar el acumulado.

### Gate Fase 1

```bash
uv run pytest tests/unit -v --cov=citeguard.core --cov-fail-under=95
uv run ruff check .
uv run ty check
```

Commit al pasar el gate.

## 5. Manejo de errores

- Frontmatter inválido: excepción de dominio con campo faltante nombrado.
- Cita fabricada: se registra en `fabricated_citations`, nunca se publica.
- Presupuesto: `BudgetExceededError`; quien orquesta decide estado `BUDGET_EXCEEDED`.
- Los modelos Pydantic validan en construcción; el core no captura errores de validación.

## 6. Verificación

- Tests unitarios deterministas, sin red ni base de datos.
- `ruff`, `ruff format --check` y `ty` limpios.
- Cobertura de `citeguard.core` `>= 95%`.
- Gate Fase 0 con PostgreSQL real y extensión `vector` presente.

## 7. Riesgos

- `ty` es joven; si bloquea patrones válidos de Pydantic se documenta la supresión mínima, nunca se desactiva el chequeo global.
- `django-ninja` + Django 5.2: fijar versiones compatibles en el lock.
- Corpus ficticio: debe ser coherente entre documentos; los tests de fases posteriores dependen de sus cifras.

## 8. Requisitos de seguridad diferidos a Fases 2-4

Estos requisitos son obligatorios antes de exponer ingesta, orquestador o API fuera del entorno de desarrollo. Se fijan aquí para que el diseño de las fases posteriores los contemple desde el inicio.

- **Ingesta:** allowlist de rutas permitidas, rechazo de symlinks y límite de tamaño por documento.
- **SQL:** consultas siempre parametrizadas y `statement_timeout` configurado en la conexión.
- **Base de datos:** el rol de aplicación no es superuser.
- **Presupuesto:** reserva atómica con lock antes de cada llamada al proveedor LLM.
- **Prompt injection:** defensas en la construcción de prompts y tratamiento del contenido recuperado como datos no confiables.
- **Timeouts:** límite global por ejecución y por llamada externa.
- **API:** autenticación, autorización, rate limit y comprobación de IDOR en todo acceso a recursos.
- **Parámetros:** clamp server-side de límites y tamaños recibidos del cliente.
- **Proveedor LLM:** política de datos que fije la retención y excluya el entrenamiento con las peticiones.
- **Imágenes:** digests fijados y scan de vulnerabilidades en CI.
- **Secret scanning:** ejecutado en CI sobre el repositorio y su historial.
- **Errores:** respuestas redactadas sin detalles internos, claves ni fragmentos de datos.

| Fase | Requisito | Gate verificable |
| --- | --- | --- |
| 2 | Ingesta: allowlist de rutas, rechazo de symlinks, límite de tamaño y topes de frontmatter | Tests de rechazo de ruta fuera de allowlist, symlink, documento sobredimensionado y frontmatter excesivo |
| 2 | SQL parametrizado y `statement_timeout` | Revisión de queries y test de timeout |
| 2 | Rol de aplicación no superuser | Comprobación `SELECT rolsuper` con resultado `false` |
| 3 | Reserva atómica de presupuesto con lock | Test de concurrencia |
| 3 | Prompt injection | Suite adversarial de prompts |
| 3 | Timeouts y concurrencia | Test de timeout global y de semáforo |
| 3 | Política del proveedor LLM | Configuración de proveedor sin retención ni entrenamiento |
| 4 | Authn, authz, rate limit, IDOR y clamp de parámetros | Tests HTTP 401/403/429/404 y parámetros clampados |

## 9. Fuera de alcance

Fases 2-5: modelos/migraciones HNSW+GIN, ingesta idempotente, búsqueda híbrida, cliente LLM real, orquestador, API, CLI, evals y ADRs de portafolio.
