# citeguard Fases 4-5 Implementation Plan

**Estado:** COMPLETED (2026-12-12) — HEAD `7a8ee2e`; Gate 2: 341 tests, 93.80% global, 98.86% core, eval fake 20/20 con integridad/abstención/recall 100%, ruff/format/ty/prek limpios.

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development o superpowers:executing-plans. Ejecutar con qa-orchestrator (Gate 1 + implementación + Gate 2).

**Goal:** Exponer citeguard por HTTP y CLI, y medir recuperación, integridad de citas y abstención con una suite de evals reproducible y documentación de portafolio.

**Source of truth:** `docs/01-spec.md`, `docs/02-architecture.md`, `docs/03-implementation-plan.md` (no editar), design doc y plan Fases 2-3.

---

## Decisiones aprobadas

1. Auth por API key estática + rate limit en memoria, single-tenant v1.
2. Añadir `OpenAICompatEmbeddingProvider` real en Fase 4.
3. Evals fake con scripts por caso y quotes resueltas a `chunk_id`.
4. Sin API key real: tabla fake reproducible + comando `--provider openai`; no fabricar resultados reales.
5. Tests HTTP por ASGI test client; demo manual en `APP_PORT=8001` (8000 ocupado).

---

# FASE 4

### Task 1: Embeddings OpenAI-compatible

**Files:** `src/citeguard/infra/llm/openai_compat.py` (o `embeddings.py`), tests `tests/integration/test_openai_embeddings.py`.

- `POST {base_url}/embeddings` con `model`, `input` batch, `dimensions` opcional.
- Retry acotado 429/5xx/JSON inválido; timeout 30s; error tipado.
- Normalizar L2 en cliente si el proveedor no lo garantiza (documentar).
- Tests con `httpx.MockTransport`: batch, dimensión exacta, retry, error final.
- Commit `feat: add openai-compatible embeddings provider`.

### Task 2: Contenedor de dependencias

**Files:** `src/citeguard/config/container.py`, `config/env.py`, tests unitarios.

- `LLM_PROVIDER=fake|openai`, default `fake`; `API_AUTH_TOKEN`, límites de rate.
- Singleton perezoso: provider LLM, embeddings, `PostgresHybridSearchStore` (open/close), repositorios, `IngestionService`, `ResearchOrchestrator`.
- `OrchestratorSettings` desde env; verifier models.
- Tests: fake wiring, openai wiring con mocks, close idempotente.
- Commit `feat: add dependency container and provider selection`.

### Task 3: Auth, rate limit y health

**Files:** `config/security.py`, `features/health/api.py`, `config/urls.py`, tests.

- API key `X-API-Key` o `Authorization: Bearer`; `secrets.compare_digest`.
- Sin `API_AUTH_TOKEN` y `DEBUG=false` → 503 cerrado. Health público.
- Rate limit LocMem: 60/min research, 10/min ingest; 429 + `Retry-After`. Documentar single-process.
- Health: `SELECT 1` + `SELECT extname ... vector`; 503 si falla.
- Tests: 401/403, 429, health OK/DB caída.
- Commit `feat: add api auth rate limiting and health`.

### Task 4: API de documentos

**Files:** `features/ingestion/api.py`, `schemas.py`, tests `test_api_documents.py`.

- `POST /api/v1/documents/ingest`: body `{path?: str}` relativo a `CORPUS_ROOT`; rechazar absolutos, `..`, symlinks, no `.md`; respuesta con contadores.
- `GET /api/v1/documents`: filtros `status`, `category`; paginación `limit/offset`; sin secretos.
- Errores de dominio → 400/413/422 sin stack traces.
- Tests: traversal/symlink 400, doc grande 413, ingesta fake, listado/filtros, auth.
- Commit `feat: add documents ingestion api`.

### Task 5: API de research

**Files:** `features/research/api.py`, `schemas.py`, tests `test_api_research.py`.

- `POST /api/v1/research`: `question` 5..2000; `max_retrieval_rounds` 1..3; `include_deprecated`; `max_cost_usd` clampado a `MAX_COST_USD`.
- Devuelve run_id, status, verified/rejected claims, unanswered, tokens, coste, latencia.
- `GET /api/v1/research/{run_id}`: traza completa (traces + claims + votos). UUID inválido/inexistente → 404.
- Errores de dominio 400/404/503; sin multi-tenant (auth + UUID no enumerable).
- Tests: research OK, auditoría, 404, clamp de rondas/coste, auth, 429.
- Commit `feat: add research api with audit trail`.

### Task 6: CLI Typer

**Files:** `src/citeguard/cli/main.py`, `src/citeguard/__init__.py`, `pyproject.toml`, tests `test_cli.py`.

- `citeguard ingest [PATH]` (default `corpus/`), `search QUERY`, `ask QUESTION`, `eval`.
- `--provider fake|openai`, `--show-audit`, `--max-rounds`, `--include-deprecated`, `--max-cost`.
- Salida legible: claims, citas (doc_id/version/section_path/quote), rechazos, estado; exit 1 en error/abstención.
- `[project.scripts] citeguard = "citeguard.cli.main:app"`.
- Tests con `CliRunner`: ingest idempotente, search, ask fake, eval smoke.
- Commit `feat: add typer cli for ingest search ask and eval`.

### Task 7: Gate Fase 4

```bash
uv run pytest tests/integration/test_api_*.py tests/integration/test_cli.py -v
uv run pytest tests/ -q --cov=citeguard --cov-fail-under=90
uv run ruff check . && uv run ruff format --check . && uv run ty check
uv run python manage.py check
uv run citeguard ingest corpus/ && uv run citeguard ingest corpus/  # segunda: skipped
uv run citeguard ask "¿Qué retención aplica POL-001?" --provider fake
docker compose config
```

---

# FASE 5

### Task 8: Dataset de 20 casos

**File:** `evals/dataset/benchmark_questions.json`.

- 4 léxicos, 4 compuestos, 4 multi-hop (RFC/POL/SLA/ADR), 4 vigencia/conflicto, 4 trampa.
- Campos: `id`, `question`, `category`, `expected_doc_ids`, `expected_status`, `must_contain_facts`, `must_not_contain_facts`, `script` (subqueries, quotes, ballots).
- Validar con test: 20 ids únicos, 4 por categoría, refs existentes en corpus, status válido.
- Commit `test: add 20-case evaluation dataset`.

### Task 9: Proveedor fake scripted

**Files:** `src/citeguard/evals/scripted.py`, tests.

- Implementa `LLMProvider` sin colas; responde por `schema` y pregunta usando el `script` del caso.
- Resuelve `chunk_id` por quote exacta contra chunks ingeridos.
- Planner, grader, synthesizer y ballots programables; trap → sin claims.
- Tests: determinismo, quotes no encontradas fallan, no usa red.
- Commit `feat: add scripted evaluation provider`.

### Task 10: Métricas y runner

**Files:** `src/citeguard/evals/metrics.py`, `src/citeguard/evals/runner.py`, `evals/runner.py`, tests.

- Métricas: Recall@6, MRR, CitationIntegrityRate, AbstentionAccuracy, VotingRejectionRate, p50/p95, rondas, tokens, coste.
- Integridad se recalcula contra contenido real del chunk.
- Runner: JSON + Markdown en `evals/reports/`; `--provider fake|openai`, `--dataset`, `--output-dir`, `--limit`.
- Baseline: `mode="dense"|"hybrid"` en `search` (default hybrid), comparación dense-only vs híbrida vs agéntica. No cambiar comportamiento actual.
- Exit 1 si integrity <100% o abstention <100%.
- Commit `feat: add evaluation metrics and runner`.

### Task 11: ADRs y README

**Files:** `docs/adr/001-postgresql-single-engine-hybrid-rag.md`, `002-deterministic-quote-gate-before-voting.md`, `003-heterogeneous-verifier-profiles.md`, `README.md`.

- ADRs con contexto, decisión, alternativas, consecuencias.
- README: propósito, Mermaid (Sectioning → Hybrid RRF + cross-ref → Synthesis → Quote gate → Voting), quickstart 2 comandos, API/CLI ejemplos, env, tabla de resultados (fake reproducible; comando openai), seguridad, límites, estado Fases 0-5.
- Corregir drift `prek.toml`/`.prek.toml` solo en README/design, no en docs/01-03.
- Commit `docs: add adrs and portfolio readme`.

### Task 12: Gate Fase 5

```bash
uv run ruff check . && uv run ruff format --check . && uv run ty check
uv run pytest tests/ -q --cov=citeguard --cov-fail-under=90
uv run prek run --all-files
uv run citeguard eval --dataset evals/dataset/benchmark_questions.json --provider fake
uv run python manage.py check
```

Expected: 20 casos, CitationIntegrity 100%, Abstention 100%, reportes JSON/MD, todo PASS.

---

## Self-review

- Cobertura: Fase 4 API/CLI/health/auth/embeddings; Fase 5 dataset/métricas/runner/fake scripted/ADRs/README.
- Seguridad: auth, rate, path guards, clamp, sin secretos, sin stack traces; IDOR single-tenant documentado.
- Honestidad: benchmark real solo con `--provider openai`; el gate usa fake y se etiqueta como tal.
- Riesgos: rate limit no multi-worker; dataset acoplado al corpus; uvicorn real se valida manualmente en `APP_PORT=8001`.
