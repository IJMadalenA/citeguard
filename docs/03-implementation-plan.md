# Plan de Implementación por Fases: `citeguard`

Ejecución secuencial e incremental diseñada para agentes de desarrollo. Cada fase exige pasar su compuerta de verificación completa antes de avanzar.

---

## Fase 0: Bootstrap, PostgreSQL con `pgvector` y Corpus Técnico
**Objetivo:** Entorno reproducible con Docker Compose, `uv`, `ruff`, `ty`, `prek` y un corpus técnico propio diseñado deliberadamente para ejercitar búsqueda híbrida, versionado y referencias cruzadas.

### Tareas
1. Inicializar proyecto con `uv init` (Python 3.13+) y dependencias: `django`, `django-ninja`, `psycopg[binary,pool]`, `pgvector`, `pydantic`, `pydantic-settings`, `httpx`, `pyyaml`, `typer`, y grupo `dev`: `pytest`, `pytest-django`, `pytest-asyncio`, `pytest-cov`, `ruff`, `ty`.
2. Configurar `ruff`, `ty` y `.prek.toml`.
3. Crear `docker-compose.yml` con servicio `db` (`pgvector/pgvector:pg17`, puerto local parametrizable en `.env`) y servicio `app` (Django-Ninja + Uvicorn para soporte `async` nativo).
4. Crear migración inicial que ejecute `CREATE EXTENSION IF NOT EXISTS vector;` antes de crear tablas.
5. Redactar un corpus técnico coherente y realista de **18 archivos Markdown** en `corpus/` (dominio ficticio de ingeniería de plataforma, seguridad y cumplimiento, por ejemplo *AegisCloud Engineering Specs*) que incluya:
   - **Especificaciones con códigos exactos** (`RFC-001` a `RFC-006`): algoritmos de firma HMAC, cabeceras HTTP exactas (`X-Aegis-Sig-256`), códigos de error numéricos (`ERR_RL_4291`), límites por plan. (Ejercita búsqueda léxica `tsvector`).
   - **Políticas con versiones vigentes y derogadas** (`POL-001` v1 `deprecated` con retención de 90 días vs `POL-001` v2 `active` con retención de 365 días; `POL-002` v1 `deprecated` vs v2 `active`). (Ejercita filtros estructurados de metadatos).
   - **Referencias cruzadas explícitas (multi-hop):** al menos 4 documentos que remiten a otro `doc_id` para excepciones o parámetros concretos (ej. `POL-001` v2 remite a `RFC-004` para cifrado y a `SLA-002` para tiempos de borrado).
   - **Excepciones numéricas y matices:** tablas con límites diferenciados por región/tier para poner a prueba al `numeric_scope_auditor`.

### Compuerta de verificación (Fase 0)
```bash
docker compose up -d db
docker compose exec db psql -U citeguard -d citeguard -c "SELECT extname FROM pg_extension WHERE extname = 'vector';"
uv run ruff check .
uv run ty check
```

---

## Fase 1: Functional Core puro (`src/citeguard/core/`)
**Objetivo:** Implementar toda la lógica algorítmica determinista sin I/O y validarla con cobertura `>= 95%`.

### Tareas
1. `contracts.py`: todos los modelos Pydantic con `frozen=True, extra="forbid"`.
2. `chunker.py`:
   - Parsear *frontmatter* YAML validando campos obligatorios.
   - Dividir Markdown por encabezados (`#`, `##`, `###`) construyendo `section_path`.
   - Subdividir secciones largas (`target_chars=1100`, `overlap_chars=150`) respetando límites de párrafos, bloques de código ```` ``` ```` y tablas Markdown sin partir filas ni bloques cercados.
3. `rrf.py`:
   - `reciprocal_rank_fusion(dense_hits, lexical_hits, k=60, top_k=6)`.
   - `consolidate_evidence_pool(per_subquery_chunks, max_chars=24000)`.
4. `cross_refs.py`:
   - `extract_cross_references(text: str, exclude_doc_ids: set[str]) -> list[str]` mediante regex estricto.
5. `citation_verifier.py`:
   - `verify_literal_citations(claims: list[AttributedClaim], pool_by_id: dict[UUID, RetrievedChunk])` validando existencia en el pool, longitud mínima y subcadena exacta tras normalizar espacios en blanco.
6. `voting_rules.py`:
   - `resolve_voting_consensus(claims_after_gate, ballots_by_role, min_support=2)` exigiendo mayoría `SUPPORTED` y `0` votos `CONTRADICTED`.
   - `resolve_research_status(...) -> ResearchStatus`.
7. `budget.py` y `prompts.py` (incluyendo los 3 prompts diferenciados de los verificadores).
8. Tests unitarios exhaustivos en `tests/unit/`:
   - Chunking con tablas y código, empate de scores en RRF, citas con 1 palabra alterada (debe fallar), citas con saltos de línea distintos pero texto idéntico (debe pasar), consenso 2 `SUPPORTED` + 1 `CONTRADICTED` (debe rechazarse), presupuesto excedido.

### Compuerta de verificación (Fase 1)
```bash
uv run pytest tests/unit -v --cov=citeguard.core --cov-fail-under=95
uv run ruff check .
uv run ty check
```

---

## Fase 2: Ingesta Idempotente y Motor Híbrido PostgreSQL
**Objetivo:** Persistir el corpus en PostgreSQL con índices HNSW + GIN y ejecutar búsquedas híbridas concurrentes verificadas con `FakeEmbeddingProvider`.

### Tareas
1. Implementar `infra/protocols.py` (`LLMProvider`, `EmbeddingProvider`, `HybridSearchStore`, `DocumentRepository`, `ResearchRepository`).
2. Implementar `infra/llm/fake.py`:
   - `FakeEmbeddingProvider`: vectorizador determinista por *feature hashing* de n-gramas de palabras y caracteres (norma L2 = 1) con la dimensión exacta configurada, permitiendo pruebas reales de similitud coseno en `pgvector` sin API externa.
   - `FakeLLMProvider`: respuestas estructuradas programables por escenario y rol de verificador, con latencia simulada opcional para demostrar concurrencia real.
3. Implementar `features/ingestion/` (`models.py`, migraciones con índices HNSW y GIN, `repository.py`, `service.py`):
   - Ingesta por lote: omite documentos con `content_sha256` sin cambios; reemplaza atómicamente los modificados; calcula `search_vector` (`to_tsvector('simple', ...)`).
4. Implementar `infra/postgres/hybrid_search.py`:
   - Consulta densa (`embedding <=> %s::vector`) + consulta léxica (`ts_rank_cd(search_vector, websearch_to_tsquery('simple', %s))`) con filtros parametrizados (`status`, `category`, `doc_ids`).
   - Fusión mediante `core/rrf.py`.
5. Escribir tests de integración reales contra PostgreSQL en `tests/integration/test_ingestion_idempotency.py` y `test_hybrid_search_pgvector.py`:
   - Verificar que re-ingestar no duplica ni llama a `embed()` de nuevo.
   - Verificar que un código exacto (`ERR_RL_4291`) sube al top-1 gracias a la rama léxica + RRF.
   - Verificar que filtrar `status="active"` excluye `POL-001` v1 (`deprecated`).

### Compuerta de verificación (Fase 2)
```bash
uv run python manage.py migrate
uv run pytest tests/integration/test_ingestion_idempotency.py tests/integration/test_hybrid_search_pgvector.py -v
```

---

## Fase 3: Cliente LLM Asíncrono y Orquestador (`ResearchOrchestrator`)
**Objetivo:** Implementar el proveedor real compatible con OpenAI (salidas estructuradas + embeddings), el orquestador asíncrono completo y su persistencia.

### Tareas
1. Implementar `infra/llm/pricing.py` y `infra/llm/openai_compat.py`:
   - Cliente asíncrono `httpx.AsyncClient` con `response_format` estricto por JSON Schema de Pydantic y validación inmediata.
   - Un único reintento acotado ante `429/5xx` o JSON malformado.
   - Medición de `prompt_tokens`, `completion_tokens`, `latency_ms` y coste USD.
2. Implementar `features/research/models.py`, migraciones y `repository.py`.
3. Implementar `features/research/service.py` (`ResearchOrchestrator`):
   - Ejecución paralela de subconsultas con `asyncio.gather` + `asyncio.Semaphore(max_concurrency)`.
   - Bucle Agentic RAG con expansión de referencias cruzadas (`follow_doc_ids`).
   - Cortocircuito `INSUFFICIENT_EVIDENCE` si `EvidencePool` queda vacío.
   - Síntesis atribuida -> Compuerta determinista de cita literal -> Panel paralelo de 3 verificadores -> Resolución de consenso.
   - Persistencia completa de `ResearchRun`, `SubQueryTrace` y `ClaimAudit`.
4. Escribir tests de integración completos en `tests/integration/test_research_orchestrator.py`:
   - **Concurrencia real (Sectioning):** 3 subconsultas con latencia simulada de `150ms` cada una deben completarse en `< 300ms` totales (probando ejecución paralela real).
   - **Multi-hop Agentic RAG:** Ronda 1 encuentra `POL-001` v2 con referencia a `RFC-004` -> Ronda 2 recupera `RFC-004` -> respuesta cita ambos.
   - **Compuerta de cita fabricada:** `FakeLLMProvider` devuelve cita alterada -> bloqueada en Compuerta 1 -> `0` llamadas a los verificadores -> `INSUFFICIENT_EVIDENCE`.
   - **Veto por Voting:** `strict_entailment` y `adversarial_skeptic` votan `SUPPORTED`, pero `numeric_scope_auditor` vota `CONTRADICTED` por cifra errónea -> afirmación descartada y registrada en `ClaimAudit`.
   - **Abstención limpia:** pregunta fuera de corpus -> `INSUFFICIENT_EVIDENCE` sin síntesis.
   - **Presupuesto agotado:** corte controlado con estado `BUDGET_EXCEEDED`.

### Compuerta de verificación (Fase 3)
```bash
uv run pytest tests/ -v --cov=citeguard --cov-fail-under=90
```

---

## Fase 4: API Django-Ninja Asíncrona y CLI Typer
**Objetivo:** Exponer ingesta, búsqueda híbrida, investigación y trazabilidad por HTTP y terminal.

### Tareas
1. Implementar `features/health/api.py`, `features/ingestion/api.py` y `features/research/api.py` (`schemas.py` + endpoints `async def`).
2. Implementar `cli/main.py` con Typer:
   - `citeguard ingest corpus/`
   - `citeguard search "..." [--status active] [--category security]`
   - `citeguard ask "..." [--max-rounds 2] [--include-deprecated] [--show-audit]`
   - `citeguard eval --dataset evals/dataset/benchmark_questions.json`
3. Escribir tests de integración HTTP en `tests/integration/test_api_research.py`.

### Compuerta de verificación (Fase 4)
```bash
uv run pytest tests/integration/test_api_research.py -v
uv run citeguard ingest corpus/
```

---

## Fase 5: Suite de Evaluaciones (`evals/`) y Documentación de Portafolio
**Objetivo:** Medir recuperación, fidelidad de citas y abstención sobre un benchmark reproducible y documentar el proyecto al estándar de producción.

### Tareas
1. Construir `evals/dataset/benchmark_questions.json` con exactamente **20 casos** etiquetados con `expected_doc_ids`, `expected_status` y `must_contain_facts` / `must_not_contain_facts`:
   - **4 preguntas simples de precisión léxica** (códigos de error, cabeceras exactas, cifras en tablas).
   - **4 preguntas compuestas (Sectioning):** combinan 2 o 3 documentos independientes en una misma consulta.
   - **4 preguntas multi-hop (Agentic RAG):** exigen seguir referencias cruzadas explícitas entre documentos.
   - **4 preguntas de vigencia y conflicto:** exigen aplicar `active` e ignorar `deprecated` (y 1 caso preguntando explícitamente por el cambio respecto a la v1 derogada).
   - **4 preguntas trampa / fuera de corpus (`INSUFFICIENT_EVIDENCE`):** preguntas plausibles cuyo dato no existe en el corpus o solo tiene soporte parcial (deben activar abstención o `PARTIAL_ANSWER`, nunca inventar).
2. Implementar `evals/metrics.py` y `evals/runner.py` calculando:
   - `Recall@6` y `MRR` a nivel de documento esperado.
   - `CitationIntegrityRate` (% de citas publicadas que existen literalmente en su chunk — debe ser **100 %**).
   - `AbstentionAccuracy` (% de acierto en casos sin evidencia — objetivo **100 %**).
   - `VotingRejectionRate` (% de afirmaciones bloqueadas por el panel).
   - Latencia mediana (p50/p95), rondas promedio, tokens y coste USD por pregunta.
3. Redactar los 3 ADRs en `docs/adr/` y el `README.md` con:
   - Arquitectura en Mermaid mostrando Sectioning, Hybrid RRF + Cross-Ref Loop y Voting Panel.
   - Tabla de resultados reales del benchmark (comparando recuperación densa sola vs híbrida RRF + Agentic RAG).
   - Arranque reproducible en 2 comandos (`docker compose up -d` + `uv run citeguard ingest corpus/`).

### Compuerta de verificación final (Fase 5)
```bash
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run pytest --cov=citeguard --cov-fail-under=90
uv run citeguard eval --dataset evals/dataset/benchmark_questions.json --provider fake
```