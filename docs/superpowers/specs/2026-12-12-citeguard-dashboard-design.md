# citeguard Dashboard — Design (Evidence Console)

**Fecha:** 2026-12-12
**Estado:** implementado y verificado
**Alcance:** dashboard de portafolio, demo pública, sin login.

## Objetivo

Consola interna ficticia de AegisCloud para mostrar, de forma visual y auditable, cómo
citeguard convierte una pregunta en claims con citas literales verificadas. El dashboard
expone el pipeline, el quote gate, el panel de votación y el benchmark de 20 casos.

## Decisiones

| Decisión | Valor |
| --- | --- |
| Framework | Next.js 16 App Router + TypeScript strict |
| UI | Tailwind CSS 4 + componentes propios + lucide-react |
| Gráficas | Recharts |
| Datos cliente | TanStack Query |
| Auth | Sin login; demo pública single-tenant |
| API key | Solo en el BFF (`app/api/proxy/[...path]`) |
| Rate limit | 20 research/hora y 10 ingest/hora por IP en el BFF |
| Idioma | Español; corpus y citas en español |
| Tema | Dark, estética de consola forense |
| Datos | Sintéticos, proveedor fake determinista |
| Deploy | Vercel (dashboard) + API Fly.io/Render + Neon pgvector |

## Rutas

| Ruta | Contenido |
| --- | --- |
| `/` | KPIs, trust stack, distribución de estados, baseline y runs recientes |
| `/research` | Historial filtrable y paginado |
| `/research/new` | Pregunta, opciones, ejemplos y stepper del pipeline |
| `/research/[id]` | Claims, citas resaltadas, rechazos, votos, evidencia y trazas |
| `/documents` | Corpus por referencia y versión, con chunks |
| `/evals` | Benchmark, baseline dense/hybrid/agentic y tabla por caso |
| `/system` | Salud, límites, seguridad y arquitectura |

## API añadida

- `GET /api/v1/research` listado con `status`, `q`, `limit`, `offset`.
- `GET /api/v1/stats` agregados para overview.
- `GET /api/v1/documents/{doc_id}` versiones y chunks.
- `GET /api/v1/research/{run_id}` enriquecido con `evidence` (contenido real).
- `GET /api/v1/evals/latest` reporte JSON del benchmark.
- `manage.py seed_demo --reset --limit 20` para datos reproducibles.

## Sistema visual

- Fondo `#080a0e`, superficie `#0d1118`, bordes `#202938`.
- Verde `#3ddc97` verified, ámbar `#f5b642` parcial, rojo `#ff6b6b` rechazo,
  azul `#5aa9ff` evidencia.
- Geist Sans + Geist Mono.
- Sidebar 240 px; tipografía mono para IDs, códigos y citas.
- La cita textual resaltada y el sello `VERIFIED` son el foco visual.

## Verificación

- `npm run typecheck` y `npm run build` limpios.
- Rutas 200 contra API real y PostgreSQL/pgvector.
- Flujo end-to-end de nueva investigación verificado con Playwright.
- Backend: 350 tests, `ruff` y `ty` limpios.

## Límites

- Los tokens y el coste son sintéticos (provider fake).
- El rate limit del BFF es en memoria y por instancia.
- El corpus y las citas son datos ficticios; el chip `Demo` lo declara.
