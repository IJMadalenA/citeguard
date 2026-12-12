# citeguard

Motor de investigación documental con citas literales verificables: recupera
fragmentos de un corpus propio, sintetiza respuestas y rechaza toda cita que no
aparezca textualmente en la fuente.

## Estado

Fases 0-5 completas:

- **Fase 0-1:** functional core puro, corpus de 18 documentos y PostgreSQL 17
  con `pgvector`.
- **Fase 2:** ingesta idempotente con frontmatter, hashing y chunking.
- **Fase 3:** orquestador de investigación, expansión de referencias cruzadas,
  síntesis y verificación.
- **Fase 4:** API HTTP y CLI operativas.
- **Fase 5:** dataset de 20 casos, runner de evaluación y reportes JSON/Markdown.
- **Dashboard:** consola Next.js en `dashboard/` con overview, investigación en vivo,
  detalle de auditoría, corpus y benchmark.

La arquitectura y las decisiones están documentadas en `docs/01-spec.md`,
`docs/02-architecture.md`, `docs/03-implementation-plan.md` y `docs/adr/`.

## Arquitectura

```mermaid
flowchart LR
    A[Sectioning] --> B[Hybrid RRF + cross-ref]
    B --> C[Synthesis]
    C --> D[Quote gate]
    D --> E[Voting]
```

1. **Sectioning:** el corpus Markdown se normaliza, divide en secciones y chunks
   con metadatos y embeddings.
2. **Hybrid RRF + cross-ref:** recuperación densa (pgvector HNSW) y léxica
   (tsvector GIN) fusionadas con Reciprocal Rank Fusion; las referencias a otros
   documentos se expanden antes de responder.
3. **Synthesis:** el LLM redacta claims con citas literales a fragmentos.
4. **Quote gate:** comprobación determinista de que cada cita existe textualmente
   en el chunk; las citas fabricadas se rechazan sin gastar tokens.
5. **Voting:** panel de tres verificadores heterogéneos (entailment, cifras,
   escepticismo) con consenso 2/3 y sin contradicciones.

## Quickstart

Requisitos: Docker, `uv` y Python 3.13+.

```bash
cp .env.example .env
docker compose up -d db
uv sync && uv run citeguard ingest corpus/
```

`docker compose up -d db` levanta PostgreSQL 17 con `pgvector` en el puerto
configurado por `POSTGRES_PORT` (5432 en `.env.example`). Los valores de
`.env.example` son placeholders solo para desarrollo local.

Comprueba que las migraciones están al día:

```bash
uv run python manage.py migrate --check
```

## Dashboard

`dashboard/` contiene la consola de portafolio: Next.js 16 + Tailwind 4 +
Recharts. El BFF mantiene la API key en servidor; el navegador nunca la recibe.
No hay login: es una demo pública con datos sintéticos y rate limit por IP.

```bash
# API en 8001 para no chocar con el puerto por defecto de Django
uv run uvicorn citeguard.config.asgi:application --port 8001

# Datos demo: 18 docs + 20 investigaciones
uv run python manage.py seed_demo --reset --limit 20

cd dashboard
cp .env.example .env.local
npm install
npm run dev
```

Abre `http://localhost:3000`. Rutas: `/` overview, `/research` historial,
`/research/new` investigación en vivo, `/research/[id]` auditoría, `/documents`
corpus, `/evals` benchmark y `/system` salud/configuración.

Variables del dashboard:

| Variable | Descripción |
| --- | --- |
| `CITEGUARD_API_URL` | URL interna de Django (default `http://127.0.0.1:8001`) |
| `CITEGUARD_API_KEY` | API key usada solo por el BFF |

## API

La API se sirve bajo `/api/v1`; todas las rutas salvo `health` requieren la
cabecera `X-API-Key` (o `Authorization: Bearer`). Configura el token en `.env`
con `API_AUTH_TOKEN`.

```bash
# Health público: comprueba PostgreSQL y pgvector
curl -s http://localhost:8000/api/v1/health

# Lanza una investigación (síncrona)
curl -s -X POST http://localhost:8000/api/v1/research \
  -H 'X-API-Key: tu-token' \
  -H 'Content-Type: application/json' \
  -d '{"question": "¿Qué retención aplica POL-001?", "max_retrieval_rounds": 2}'

# Recupera el detalle y la auditoría de una ejecución
curl -s http://localhost:8000/api/v1/research/<run_id> \
  -H 'X-API-Key: tu-token'
```

El detalle incluye trazas de recuperación, claims, citas válidas, citas
fabricadas y votos del panel.

## CLI

```bash
uv run citeguard ingest corpus/          # ingesta idempotente
uv run citeguard search "ERR_RL_4291"    # búsqueda híbrida
uv run citeguard ask "¿Qué retención aplica POL-001?" --show-audit
uv run citeguard eval --dataset evals/dataset/benchmark_questions.json --provider fake
```

`--provider fake|openai` selecciona el proveedor LLM. `fake` es determinista y
no necesita red ni API key; `openai` requiere `LLM_API_KEY` y consume tokens
reales. `--show-audit` imprime trazas y estados de claims en `ask`.

## Evaluación

El dataset versionado tiene 20 casos (lexical, compound, multihop, versioning y
trap). El runner genera `evals/reports/report.json` y `report.md`.

Resultados **fake reproducibles** (proveedor determinista, sin llamadas a
OpenAI; las latencias varían ligeramente con la máquina):

Las métricas de recuperación/citas son deterministas con el proveedor fake; las latencias dependen de la máquina.

| Métrica | Valor |
| --- | --- |
| Casos | 20 |
| Recall@6 | 1.0 |
| MRR | 0.8 |
| CitationIntegrity | 100% |
| Abstention | 100% |
| VotingRejection | 0% |
| p50 | ~9–12 ms (varía) |
| p95 | ~15–21 ms (varía) |
| Rondas medias | 1.4 |
| Tokens medios | 15097.85 |
| Coste medio | 0.0 USD |

Estos números son del proveedor `fake` y no miden calidad de un LLM real. Para
una evaluación real hace falta una API key; no se publican resultados reales
fabricados:

```bash
uv run citeguard eval --dataset evals/dataset/benchmark_questions.json --provider openai
```

## Seguridad y límites

- **Autenticación:** API key estática por cabecera `X-API-Key` o Bearer. Con
  `DEBUG=false` y `API_AUTH_TOKEN` vacío la API falla cerrada (503).
- **Rate limit:** en memoria y por proceso (60 req/min research, 10 req/min
  ingesta). No se comparte entre workers ni réplicas; para escalar horizontal
  hace falta un almacén compartido (por ejemplo Redis).
- **Single-tenant:** no hay aislamiento por organización ni por usuario; el
  token da acceso a todo el corpus y a todas las ejecuciones.
- **IDOR:** los `run_id` son UUID aleatorios, no secuenciales, lo que mitiga la
  enumeración; no sustituye a un control de autorización por recurso.
- **Path guards:** la ingesta HTTP solo acepta rutas relativas dentro de
  `CORPUS_ROOT`, rechaza `..`, rutas absolutas y symlinks.
- **Secretos:** no se versionan credenciales; `.env` es local y
  `.env.example` solo contiene placeholders de desarrollo.
- **Límites:** sin streaming, sin cola de trabajos (el POST espera la
  investigación completa), coste y tokens acotados por ejecución
  (`MAX_COST_USD`, `MAX_TOKENS_PER_RUN`), y sin despliegue multi-tenant.

## Calidad

```bash
uv run ruff check
uv run ruff format --check
uv run ty check
uv run prek run --all-files   # configuración en prek.toml
uv run pytest
```
