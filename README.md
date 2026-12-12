<p align="center">
  <img src="docs/assets/citeguard-mark.svg" width="88" alt="CiteGuard" />
</p>

<h1 align="center">CiteGuard</h1>

<p align="center">
  <strong>Investigación documental con citas que puedes verificar.</strong><br/>
  Motor de evidencia y auditoría sobre corpus técnicos, normativos y contractuales.
</p>

<p align="center">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB?style=flat-square&amp;logo=python&amp;logoColor=white" />
  <img alt="Django 5.2" src="https://img.shields.io/badge/Django-5.2-092E20?style=flat-square&amp;logo=django&amp;logoColor=white" />
  <img alt="PostgreSQL 17 + pgvector" src="https://img.shields.io/badge/PostgreSQL-17%20%2B%20pgvector-4169E1?style=flat-square&amp;logo=postgresql&amp;logoColor=white" />
  <img alt="Next.js 16" src="https://img.shields.io/badge/Next.js-16-000000?style=flat-square&amp;logo=nextdotjs&amp;logoColor=white" />
  <img alt="350 tests" src="https://img.shields.io/badge/tests-350%20passing-3ddc97?style=flat-square" />
  <img alt="Coverage 93.07%" src="https://img.shields.io/badge/coverage-93.07%25-3ddc97?style=flat-square" />
</p>

<p align="center">
  <a href="#arquitectura">Arquitectura</a> ·
  <a href="#patrones-agénticos">Patrones agénticos</a> ·
  <a href="#quickstart">Quickstart</a> ·
  <a href="#evaluación">Evaluación</a> ·
  <a href="#seguridad-y-límites">Seguridad</a>
</p>

![Dashboard de CiteGuard](docs/assets/dashboard-overview.png)

## Qué es CiteGuard

CiteGuard responde preguntas compuestas sobre un corpus propio y **solo publica
afirmaciones que puede respaldar con una cita textual**. No es un chatbot sobre
documentos: es una canalización de evidencia con dos invariantes obligatorias.

1. **Trazabilidad literal.** Cada claim queda vinculado a un `chunk_id` real de
   la ejecución y a una cita que aparece literalmente en ese fragmento.
2. **Abstención explícita.** Si el corpus no contiene evidencia suficiente, la
   respuesta es `INSUFFICIENT_EVIDENCE`; no se rellena el hueco con una
   invención.

El proyecto incluye el motor, una API asíncrona, una CLI y una consola de
auditoría en Next.js. El corpus de demostración es **AegisCloud**, un dominio
ficticio de ingeniería, seguridad y cumplimiento: 18 documentos Markdown, 127
chunks y referencias cruzadas reales entre políticas, RFC, SLA y ADRs.

### Por qué es distinto

| Garantía | Cómo se implementa |
| --- | --- |
| **Cita literal o no existe** | Compuerta determinista de cita: `chunk_id` debe pertenecer al pool de la ejecución y el quote debe ser subcadena exacta tras normalizar espacios. Las citas fabricadas se descartan **antes** de gastar tokens en el panel. |
| **Nada se publica sin consenso** | Tres verificadores heterogéneos (`strict_entailment`, `numeric_scope_auditor`, `adversarial_skeptic`). Un claim se verifica solo con `>= 2 SUPPORTED` y **cero** `CONTRADICTED`. |
| **Cada run es auditable** | Persistencia de subconsultas, rondas, cobertura, chunks recuperados, citas válidas y fabricadas, votos individuales, tokens, coste y latencia. |
| **El presupuesto no se desborda** | Reserva atómica de tokens/coste antes de cada llamada, con reconciliación al liquidar. |

## Estado del proyecto

| Fase | Entregado |
| --- | --- |
| **0-1** | Functional core puro, corpus AegisCloud de 18 documentos, PostgreSQL 17 + pgvector, tooling de calidad |
| **2** | Ingesta idempotente por SHA-256, chunking estructural, búsqueda híbrida (HNSW + GIN/tsvector), RRF, rol DB no-superuser |
| **3** | Cliente OpenAI-compatible, modelo de auditoría, presupuesto atómico, orquestador Sectioning + Agentic RAG + Voting |
| **4** | API Django-Ninja asíncrona, auth por API key, rate limit, CLI Typer |
| **5** | Dataset de 20 casos, proveedor scripted, métricas, runner JSON/Markdown, ADRs y README |
| **Dashboard** | Consola Next.js 16: overview, investigación en vivo, auditoría, corpus, benchmark y salud del sistema |

## Arquitectura

```mermaid
flowchart TB
    subgraph CLIENT["Cliente"]
        UI["Dashboard Next.js 16<br/>consola de auditoría"]
        CLI["CLI Typer<br/>ingest · search · ask · eval"]
    end

    BFF["BFF route handlers<br/>API key server-side · rate limit por IP"]

    subgraph API["API · Django 5.2 + Django-Ninja"]
        H["/health"]
        DOC["/documents"]
        RES["/research"]
        OBS["/stats · /evals"]
    end

    subgraph ORCH["ResearchOrchestrator"]
        PL["1 · Planner<br/>1..4 subqueries"]
        SEC["2 · Sectioning<br/>gather + Semaphore(4)"]
        RAG["3 · Agentic RAG<br/>híbrida + cross-refs + grader"]
        SYN["4 · Synthesis<br/>claims atribuidos"]
        GATE["5 · Quote gate<br/>determinista · 0 tokens"]
        VOTE["6 · Voting<br/>3 perfiles"]
        PL --> SEC --> RAG --> SYN --> GATE --> VOTE
    end

    subgraph CORE["Functional core puro"]
        C1["chunker · rrf · cross_refs"]
        C2["citation_verifier · voting_rules · budget"]
    end

    PG[("PostgreSQL 17<br/>pgvector HNSW · tsvector GIN")]
    LLM["OpenAI-compatible<br/>chat + embeddings"]

    UI --> BFF --> API
    CLI --> ORCH
    API --> ORCH
    ORCH --> CORE
    ORCH <--> PG
    ORCH <--> LLM
    API <--> PG
```

**Separación funcional.** `core/` es Python puro, síncrono y sin I/O: chunking,
RRF, referencias cruzadas, verificación de citas, reglas de votación, presupuesto
y prompts. `infra/` contiene los adaptadores (LLM, embeddings, PostgreSQL,
telemetría) detrás de `Protocol`. `features/` son slices verticales: ingesta,
research, health y dashboard. La regla de dependencias es unidireccional:
`features -> core` y `features -> infra/protocols`.

**Una sola base de datos.** PostgreSQL 17 concentra el conocimiento
(`Document`, `DocumentChunk` con `pgvector` + `tsvector`) y la auditoría
(`ResearchRun`, `SubQueryTrace`, `ClaimAudit`). La búsqueda densa y la léxica
comparten filtros SQL y se fusionan con Reciprocal Rank Fusion.

## Patrones agénticos

CiteGuard implementa tres patrones que se complementan. Ninguno confía en que el
LLM "se porte bien": cada paso tiene una compuerta determinista.

### 1. Sectioning — paralelizar la pregunta, no el vector

```mermaid
flowchart LR
    Q["Pregunta compuesta"] --> PL["Planner<br/>salida estructurada"]
    PL --> Q1["SubQuery 1<br/>semantic + keywords + filters"]
    PL --> Q2["SubQuery 2"]
    PL --> QN["SubQuery N<br/>1..4"]
    Q1 --> G["asyncio.gather<br/>Semaphore(4)"]
    Q2 --> G
    QN --> G
    G --> POOL["EvidencePool<br/>dedupe + 24k chars"]
```

El planner emite entre 1 y 4 subconsultas atómicas, cada una con
`semantic_query`, `lexical_keywords` y filtros estructurados (`doc_status`,
`category`, `doc_ids`). Las subconsultas se ejecutan en paralelo con
`asyncio.gather` y un semáforo configurable. Así una pregunta que mezcla
retención, cifrado y borrado no colapsa en un único vector promedio.

### 2. Agentic RAG — recuperar, evaluar y refinar

```mermaid
flowchart TD
    A["SubQuery + filtros"] --> B["Embedding"]
    B --> C["Densa<br/>pgvector HNSW · top 15"]
    B --> D["Léxica<br/>tsvector GIN · top 15"]
    C --> E["RRF k=60<br/>top 6"]
    D --> E
    E --> F["CrossRefDetector<br/>RFC / POL / SLA / ADR"]
    F --> H["Grader<br/>relevancia + cobertura"]
    H -->|SUFFICIENT o última ronda| I["Chunks relevantes"]
    H -->|PARTIAL / INSUFFICIENT| J["Query refinada<br/>+ follow_doc_ids"]
    J --> A
```

Cada ronda combina similitud coseno y búsqueda léxica, fusiona rankings con RRF
y detecta referencias cruzadas de forma determinista (sin LLM). El grader decide
si la cobertura es suficiente; si no, reformula la consulta y añade los
documentos enlazados. El bucle está acotado por `max_retrieval_rounds` (máximo
absoluto 3) y por el presupuesto de la ejecución.

### 3. Voting — dos compuertas antes de publicar

```mermaid
flowchart LR
    S["Synthesis<br/>claims + citas"] --> G{"Quote gate<br/>chunk existe + quote literal >= 15"}
    G -->|inválida| R1["FABRICATED_CITATION<br/>REJECTED_UNGROUNDED<br/>0 tokens"]
    G -->|válida| V["Panel paralelo<br/>3 verificadores"]
    V --> V1["strict_entailment"]
    V --> V2["numeric_scope_auditor"]
    V --> V3["adversarial_skeptic"]
    V1 --> C{"Consenso<br/>>= 2 SUPPORTED<br/>0 CONTRADICTED"}
    V2 --> C
    V3 --> C
    C -->|sí| OK["VERIFIED"]
    C -->|no| R2["REJECTED_BY_VOTING"]
    OK --> ST["ANSWERED / PARTIAL_ANSWER"]
    R1 --> ST2["PARTIAL_ANSWER / INSUFFICIENT_EVIDENCE"]
```

La primera compuerta es código puro y cuesta cero tokens. Solo los claims que
superan la cita literal llegan a los tres verificadores. El consenso exige
mayoría de soporte y veto absoluto de cualquier contradicción. El estado final
distingue `ANSWERED`, `PARTIAL_ANSWER` e `INSUFFICIENT_EVIDENCE`, y los claims
rechazados permanecen en la auditoría.

## Stack

| Capa | Tecnología |
| --- | --- |
| Lenguaje | Python 3.13 + `uv` |
| API | Django 5.2, Django-Ninja, Pydantic v2, ASGI/Uvicorn |
| Core | Python puro, sin Django/httpx/asyncio |
| Retrieval | PostgreSQL 17, `pgvector` HNSW (`vector_cosine_ops`), `tsvector` GIN, RRF |
| LLM | `httpx` OpenAI-compatible, JSON Schema estructurado, retry acotado |
| CLI | Typer |
| Dashboard | Next.js 16 App Router, React 19, TypeScript strict, Tailwind 4, Recharts, TanStack Query |
| Calidad | pytest, pytest-django, pytest-asyncio, coverage, ruff, ty, prek |
| Entorno | Docker Compose, PostgreSQL 17 + pgvector, imagen non-root |

## Dashboard

La consola de portafolio convierte la auditoría en algo legible. El BFF de
Next.js mantiene la API key en el servidor: el navegador nunca la recibe.

| | |
| --- | --- |
| **Overview** | KPIs, trust stack, distribución de estados, baseline dense/hybrid/agentic y runs recientes |
| **Research** | Historial filtrable por estado y búsqueda |
| **Nueva investigación** | Formulario con stepper, rondas, coste y opción de historial |
| **Detalle** | Claims, citas resaltadas, rechazos, matriz de votos, evidencia y trazas; export JSON/Markdown |
| **Documents** | Corpus agrupado por `doc_id` y versión, con chunks |
| **Evaluations** | Benchmark de 20 casos, baseline y métricas por caso |
| **System** | Salud de PostgreSQL/pgvector, configuración efectiva y pipeline |

<p align="center">
  <img src="docs/assets/research-audit.png" alt="Auditoría de una investigación" width="49%" />
  <img src="docs/assets/benchmark.png" alt="Benchmark de evaluaciones" width="49%" />
</p>

<p align="center">
  <img src="docs/assets/new-research.png" alt="Nueva investigación" width="49%" />
</p>

## Quickstart

Requisitos: Docker, `uv` y Node.js 20+.

```bash
cp .env.example .env
# Edita .env: POSTGRES_PASSWORD, APP_DB_PASSWORD, DJANGO_SECRET_KEY y API_AUTH_TOKEN.
# Si 5432/8001 están ocupados, cambia POSTGRES_PORT/APP_PORT y actualiza
# los puertos de DATABASE_URL y DATABASE_ADMIN_URL.

docker compose up -d --build
uv run citeguard ingest corpus/
uv run python manage.py seed_demo --reset --limit 20
```

La API queda en `http://127.0.0.1:8001` (o el `APP_PORT` configurado).
Comprueba que responde:

```bash
curl -s http://127.0.0.1:8001/api/v1/health
```

Arranca el dashboard en otra terminal:

```bash
cd dashboard
cp .env.example .env.local
# CITEGUARD_API_KEY debe coincidir con API_AUTH_TOKEN del .env raíz.
npm ci
npm run dev
```

Abre `http://localhost:3000`.

> **Nota sobre el volumen de PostgreSQL.** El rol `citeguard_app` se crea en el
> primer arranque de un volumen limpio. Si el volumen ya existía, ejecuta
> `docker compose down -v` (borra los datos locales) o crea el rol manualmente.
> Los datos del corpus y del seed son reproducibles.

### Sin Docker para la API

```bash
docker compose up -d db
uv run python manage.py migrate --database=admin
uv run uvicorn citeguard.config.asgi:application --port 8001
```

## API

Todas las rutas salvo `/health` requieren `X-API-Key` o
`Authorization: Bearer`. El token se configura con `API_AUTH_TOKEN`.

```bash
# Health público: PostgreSQL + extensión vector
curl -s http://localhost:8001/api/v1/health

# Ingesta idempotente del corpus
curl -s -X POST http://localhost:8001/api/v1/documents/ingest \
  -H 'X-API-Key: tu-token' \
  -H 'Content-Type: application/json' \
  -d '{"path": "corpus"}'

# Investigación (síncrona)
curl -s -X POST http://localhost:8001/api/v1/research \
  -H 'X-API-Key: tu-token' \
  -H 'Content-Type: application/json' \
  -d '{"question": "¿Qué retención aplica POL-001?", "max_retrieval_rounds": 2}'

# Auditoría completa de una ejecución
curl -s http://localhost:8001/api/v1/research/<run_id> \
  -H 'X-API-Key: tu-token'
```

El detalle incluye trazas de recuperación, claims, citas válidas y fabricadas,
votos del panel, evidencia y métricas de coste/latencia.

## CLI

```bash
uv run citeguard ingest corpus/          # ingesta idempotente
uv run citeguard search "ERR_RL_4291"    # búsqueda híbrida
uv run citeguard ask "¿Qué retención aplica POL-001?" --show-audit
uv run citeguard eval --dataset evals/dataset/benchmark_questions.json --provider fake
```

`--provider fake` es determinista, no usa red y no consume tokens. `openai`
requiere `LLM_API_KEY` y ejecuta el proveedor real. `--show-audit` imprime
trazas, cobertura y estados de claims.

## Evaluación

El dataset versionado contiene 20 casos repartidos en cinco familias: léxicos,
compuestos, multi-hop, vigencia/conflicto y trampa. El runner genera
`evals/reports/report.json` y `report.md`.

Resultados **fake reproducibles** (sin llamadas externas; las latencias varían
con la máquina):

| Métrica | Valor |
| --- | --- |
| Casos | 20 / 20 |
| Recall@6 | 1.00 |
| MRR | 0.80 |
| Citation Integrity | 100% |
| Abstention Accuracy | 100% |
| Voting Rejection | 0% * |
| p50 / p95 | ≈ 10 ms / ≈ 20 ms |
| Rondas medias | 1.40 |
| Coste medio | 0.00 USD |

\* El dataset no incluye un caso de veto; el veto numérico se cubre en los tests
de integración del orquestador (2 `SUPPORTED` + 1 `CONTRADICTED`).

> **Honestidad de resultados.** Estas cifras miden el proveedor `fake`
> determinista, no la calidad de un LLM real. Para una evaluación real hace
> falta una API key; no se publican números reales que no se hayan ejecutado:

```bash
uv run citeguard eval --dataset evals/dataset/benchmark_questions.json --provider openai
```

## Seguridad y límites

- **Autenticación:** API key estática por cabecera. Con `DEBUG=false` y
  `API_AUTH_TOKEN` vacío, la API falla cerrada con 503.
- **Rate limit:** en memoria, por proceso (60 req/min research y 10 req/min
  ingesta en la API; 20/h y 10/h en el BFF del dashboard). No se comparte entre
  workers ni réplicas.
- **Single-tenant:** no hay aislamiento por usuario u organización. El token da
  acceso a todo el corpus y a todas las ejecuciones.
- **IDOR:** los `run_id` son UUID aleatorios, no secuenciales; eso mitiga la
  enumeración, pero no sustituye un control de autorización por recurso.
- **Path guards:** la ingesta HTTP solo acepta rutas relativas dentro de
  `CORPUS_ROOT`; rechaza `..`, rutas absolutas y symlinks, y limita tamaño,
  frontmatter y tags.
- **Presupuesto:** tokens y coste acotados por ejecución (`MAX_TOKENS_PER_RUN`,
  `MAX_COST_USD`), con reserva atómica antes de cada llamada.
- **Datos:** el corpus y las ejecuciones del dashboard son sintéticos. No hay
  login ni datos personales.
- **Límites v1:** sin streaming, sin cola de trabajos (el POST espera la
  investigación completa), sin multiusuario y sin conectores externos.

## Calidad

```bash
uv run pytest                          # 350 tests
uv run pytest tests/unit               # 255 unitarios
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run prek run --all-files
```

Estado del último gate: **350 tests**, **93.07% de cobertura global**,
**98.86% en `core/`**, `ruff`/`ty`/`prek` limpios. El dashboard pasa
`npm run typecheck` y `npm run build`; el flujo crítico se validó con Playwright
(formulario → POST → detalle con cita verificada).

## Estructura

```text
citeguard/
├── src/citeguard/
│   ├── core/          # functional core puro: chunking, RRF, quote gate, voting
│   ├── infra/         # adapters: LLM, embeddings, PostgreSQL, fake providers
│   ├── features/      # ingestion, research, health, dashboard
│   ├── config/        # settings, API, container, ASGI
│   └── cli/           # Typer: ingest, search, ask, eval
├── dashboard/         # Next.js 16 evidence console
├── corpus/            # 18 documentos AegisCloud
├── evals/             # dataset de 20 casos, métricas, runner
├── tests/             # unitarios e integración real con PostgreSQL
└── docs/              # spec, arquitectura, ADRs, design docs
```

## Documentación

- [`docs/01-spec.md`](docs/01-spec.md) — especificación funcional y técnica.
- [`docs/02-architecture.md`](docs/02-architecture.md) — arquitectura, contratos y flujo.
- [`docs/03-implementation-plan.md`](docs/03-implementation-plan.md) — plan por fases.
- [`docs/adr/`](docs/adr/) — decisiones: motor único, quote gate, perfiles de verificación.
- [`docs/superpowers/specs/2026-12-12-citeguard-dashboard-design.md`](docs/superpowers/specs/2026-12-12-citeguard-dashboard-design.md) — diseño de la consola.

## Roadmap

- Benchmark con proveedor real y API key (resultados honestos, no fabricados).
- Auth multiusuario/OIDC y rate limit compartido (Redis).
- Cola de trabajos y streaming de runs.
- Más corpus y familias de evaluación con vetos numéricos explícitos.

---

<p align="center">
  <sub>CiteGuard v1.0 · corpus sintético AegisCloud · demo de portafolio</sub>
</p>
