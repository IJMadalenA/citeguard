# CiteGuard Evidence Console

Dashboard de portafolio para `citeguard`. Consola interna ficticia de AegisCloud con datos
sintéticos: cada afirmación se puede rastrear hasta su cita literal.

## Stack

- Next.js 16 (App Router) + TypeScript
- Tailwind CSS 4
- Recharts
- TanStack Query
- BFF en route handlers: la API key de Django nunca llega al navegador

## Arranque local

```bash
# 1. API (desde la raíz del repo)
uv run uvicorn citeguard.config.asgi:application --port 8001

# 2. Datos demo
uv run python manage.py seed_demo --reset --limit 20

# 3. Dashboard
cd dashboard
cp .env.example .env.local
npm install
npm run dev
```

Abre `http://localhost:3000`.

## Variables

| Variable | Descripción |
| --- | --- |
| `CITEGUARD_API_URL` | URL interna de la API Django (por defecto `http://127.0.0.1:8001`) |
| `CITEGUARD_API_KEY` | API key usada solo por el BFF |

## Rutas

- `/` Overview: KPIs, distribución de estados, baseline y runs recientes.
- `/research` Listado filtrable.
- `/research/new` Nueva investigación con stepper del pipeline.
- `/research/[id]` Auditoría: claims, citas resaltadas, votos, evidencia y trazas.
- `/documents` Corpus por versión con chunks.
- `/evals` Benchmark de 20 casos y baseline dense/hybrid/agentic.
- `/system` Salud, límites, seguridad y arquitectura.

## Notas

- Sin login: demo pública. El BFF limita 20 research/hora y 10 ingest/hora por IP.
- El proveedor por defecto es `fake`; las métricas del benchmark son reproducibles, no de un LLM real.
- El chip `Demo` y la nota de datos sintéticos son deliberados.
