# citeguard

Motor de investigación documental con citas literales verificables: recupera fragmentos de un corpus propio, sintetiza respuestas y rechaza toda cita que no aparezca textualmente en la fuente.

## Estado

Fases 0-1 completas (foundation): functional core puro, corpus de 18 documentos y PostgreSQL 17 con `pgvector`. Las Fases 2-5 (ingesta real, orquestador, API, CLI y evals) están pendientes.

## Quickstart

```bash
cp .env.example .env   # ajusta POSTGRES_PORT si 5432 está ocupado
docker compose up -d db
uv sync
uv run pytest
```

Los valores de `.env.example` son placeholders solo para desarrollo local; no son credenciales de producción.

Comprueba que las migraciones están al día:

```bash
uv run python manage.py migrate --check
```

La API y la CLI llegan en fases posteriores.
