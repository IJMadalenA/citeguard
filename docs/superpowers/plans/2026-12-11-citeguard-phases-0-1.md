# citeguard Fases 0-1 Implementation Plan

> **Status: COMPLETED 2026-12-11 — Gate 2 PASS.** 163 tests, 98.95% core coverage, mutation 85.83%, ruff/format/ty clean, pgvector verified.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar el bootstrap reproducible (uv + PostgreSQL 17/pgvector + tooling + corpus de 18 docs) y el Functional Core puro de citeguard con cobertura >= 95%.

**Architecture:** `src/citeguard/core/` contiene lógica determinista sin I/O; `config/` expone settings y ASGI; `features/ingestion/` nace como app Django solo para alojar la migración que habilita `vector`. Fases 2-5 no se tocan.

**Tech Stack:** Python 3.13, uv, Django 5.2 + django-ninja, psycopg 3, pgvector, pydantic v2, pytest, ruff, ty, prek, Docker Compose, PostgreSQL 17 (`pgvector/pgvector:pg17`).

**Source of truth:** `docs/01-spec.md`, `docs/02-architecture.md`, `docs/03-implementation-plan.md`, `docs/superpowers/specs/2026-12-11-citeguard-foundation-design.md`.

---

## File map (Fases 0-1)

| Archivo | Responsabilidad |
| --- | --- |
| `pyproject.toml`, `.python-version` | Proyecto uv, dependencias y config de ruff/pytest/ty |
| `manage.py`, `src/citeguard/config/{settings,urls,asgi,env}.py` | Bootstrap Django y configuración por env |
| `src/citeguard/features/ingestion/` | App mínima + migración `CREATE EXTENSION vector` |
| `docker-compose.yml`, `Dockerfile`, `.env.example` | Entorno reproducible db/app |
| `.prek.toml`, `.gitignore` | Hooks y exclusión de artefactos |
| `corpus/*.md` (18) | Corpus AegisCloud con frontmatter, códigos, versiones y cross-refs |
| `src/citeguard/core/contracts.py` | DTOs Pydantic inmutables |
| `src/citeguard/core/chunker.py` | Frontmatter + chunking estructural |
| `src/citeguard/core/rrf.py` | RRF y consolidación de evidencia |
| `src/citeguard/core/cross_refs.py` | Extracción de `doc_id` citados |
| `src/citeguard/core/citation_verifier.py` | Compuerta de cita literal |
| `src/citeguard/core/voting_rules.py` | Consenso y estado final |
| `src/citeguard/core/budget.py` | Presupuesto de tokens/coste |
| `src/citeguard/core/prompts.py` | Constructores de mensajes |
| `tests/unit/*.py` | Pruebas deterministas del core y del corpus |

Regla dura: `core/` no importa `django`, `psycopg`, `httpx` ni `asyncio`.

---

### Task 1: Proyecto uv y dependencias

**Files:**
- Create: `pyproject.toml`, `.python-version`, `src/citeguard/__init__.py`
- Test: comando de verificación

- [ ] **Step 1: Inicializar proyecto**

```bash
cd /home/ijmadalena/orca/workspaces/citeguard/citeguard
uv init --package --python 3.13 --name citeguard .
```

Expected: crea `pyproject.toml`, `.python-version` (3.13), `src/citeguard/__init__.py`, `README.md`.

- [ ] **Step 2: Añadir dependencias**

```bash
uv add django "django-ninja" "psycopg[binary,pool]" pgvector pydantic pydantic-settings httpx pyyaml typer "uvicorn[standard]"
uv add --dev pytest pytest-django pytest-asyncio pytest-cov ruff ty prek
```

Expected: `uv.lock` generado; `uv sync` resuelve con Python 3.13.

- [ ] **Step 3: Configurar `pyproject.toml`**

Añadir al final:

```toml
[tool.ruff]
line-length = 100
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM", "RUF"]

[tool.pytest.ini_options]
pythonpath = ["src"]
DJANGO_SETTINGS_MODULE = "citeguard.config.settings"
asyncio_mode = "auto"
testpaths = ["tests"]

[tool.coverage.run]
source = ["citeguard.core"]

[tool.coverage.report]
show_missing = true
```

- [ ] **Step 4: Verificar entorno**

Run: `uv run python -c "import django, citeguard; print(django.get_version())"`
Expected: imprime `5.2.x` sin errores.

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml uv.lock .python-version src/citeguard/__init__.py README.md
git commit -m "chore: bootstrap uv project and dependencies"
```

---

### Task 2: Esqueleto Django y settings por entorno

**Files:**
- Create: `manage.py`
- Create: `src/citeguard/config/__init__.py`, `settings.py`, `urls.py`, `asgi.py`, `env.py`
- Create: `src/citeguard/features/__init__.py`
- Create: `src/citeguard/features/ingestion/__init__.py`, `apps.py`, `models.py`, `migrations/__init__.py`

- [ ] **Step 1: `manage.py`**

```python
import os
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "citeguard.config.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)
```

- [ ] **Step 2: `config/env.py`**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgres://citeguard:citeguard@localhost:5432/citeguard"
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_chat_model: str = "gpt-4o-mini"
    llm_grader_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    max_concurrency: int = 4
    max_tokens_per_run: int = 28000
    max_cost_usd: float = 0.20


settings = Settings()
```

- [ ] **Step 3: `config/settings.py`**

```python
from urllib.parse import urlparse

from citeguard.config.env import settings as env

SECRET_KEY = "dev-only-not-for-production"
DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "citeguard.features.ingestion",
]

MIDDLEWARE: list[str] = []
ROOT_URLCONF = "citeguard.config.urls"
ASGI_APPLICATION = "citeguard.config.asgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

_db = urlparse(env.database_url)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _db.path.lstrip("/"),
        "USER": _db.username,
        "PASSWORD": _db.password,
        "HOST": _db.hostname,
        "PORT": _db.port or 5432,
    }
}

EMBEDDING_DIMENSIONS = env.embedding_dimensions
MAX_CONCURRENCY = env.max_concurrency
MAX_TOKENS_PER_RUN = env.max_tokens_per_run
MAX_COST_USD = env.max_cost_usd
```

- [ ] **Step 4: `config/urls.py`, `config/asgi.py`**

```python
# urls.py
urlpatterns: list = []
```

```python
# asgi.py
import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "citeguard.config.settings")
application = get_asgi_application()
```

- [ ] **Step 5: App de ingesta mínima**

```python
# apps.py
from django.apps import AppConfig


class IngestionConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "citeguard.features.ingestion"
```

`models.py` queda vacío en esta fase.

- [ ] **Step 6: Verificar**

Run: `uv run python manage.py check`
Expected: `System check identified no issues (0 silenced).`

- [ ] **Step 7: Commit**

```bash
git add manage.py src/citeguard/config src/citeguard/features
git commit -m "feat: add django skeleton and env settings"
```

---

### Task 3: Tooling de calidad y entorno de ejemplo

**Files:**
- Create: `.gitignore`, `.env.example`, `.prek.toml`

- [ ] **Step 1: `.gitignore`**

```gitignore
.env
.venv/
__pycache__/
*.pyc
.pytest_cache/
.ruff_cache/
.coverage
htmlcov/
evals/reports/
```

- [ ] **Step 2: `.env.example`**

```dotenv
DATABASE_URL=postgres://citeguard:citeguard@localhost:5432/citeguard
POSTGRES_DB=citeguard
POSTGRES_USER=citeguard
POSTGRES_PASSWORD=citeguard
POSTGRES_PORT=5432
APP_PORT=8000
LLM_BASE_URL=https://api.openai.com/v1
LLM_API_KEY=
LLM_CHAT_MODEL=gpt-4o-mini
LLM_GRADER_MODEL=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536
```

- [ ] **Step 3: `.prek.toml`**

```toml
[[repos]]
repo = "local"
hooks = [
  { id = "ruff-check", name = "ruff check", entry = "uv run ruff check", language = "system", pass_filenames = false },
  { id = "ruff-format", name = "ruff format check", entry = "uv run ruff format --check", language = "system", pass_filenames = false },
  { id = "ty-check", name = "ty check", entry = "uv run ty check", language = "system", pass_filenames = false },
]
```

- [ ] **Step 4: Formatear y verificar**

```bash
uv run ruff format .
uv run ruff check .
uv run ty check
uv run prek run --all-files
```

Expected: los cuatro comandos exit 0. Si `ty` falla por un patrón válido de Django/Pydantic, aplicar la supresión mínima local y documentarla en el commit.

- [ ] **Step 5: Commit**

```bash
git add .gitignore .env.example .prek.toml
git commit -m "chore: add quality tooling and environment template"
```

---

### Task 4: Docker Compose, Dockerfile y extensión vectorial

**Files:**
- Create: `docker-compose.yml`, `Dockerfile`
- Create: `src/citeguard/features/ingestion/migrations/0001_enable_vector.py`

- [ ] **Step 1: `docker-compose.yml`**

```yaml
services:
  db:
    image: pgvector/pgvector:pg17
    environment:
      POSTGRES_DB: ${POSTGRES_DB:-citeguard}
      POSTGRES_USER: ${POSTGRES_USER:-citeguard}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:-citeguard}
    ports:
      - "${POSTGRES_PORT:-5432}:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-citeguard} -d ${POSTGRES_DB:-citeguard}"]
      interval: 5s
      timeout: 5s
      retries: 20

  app:
    build: .
    env_file: .env
    environment:
      DATABASE_URL: postgres://${POSTGRES_USER:-citeguard}:${POSTGRES_PASSWORD:-citeguard}@db:5432/${POSTGRES_DB:-citeguard}
    ports:
      - "${APP_PORT:-8000}:8000"
    depends_on:
      db:
        condition: service_healthy

volumes:
  pgdata:
```

- [ ] **Step 2: `Dockerfile`**

```dockerfile
FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy

COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-install-project --no-dev

COPY . .
RUN uv sync --frozen --no-dev

CMD ["uv", "run", "uvicorn", "citeguard.config.asgi:application", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 3: Migración de extensión**

```python
from django.db import migrations


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.RunSQL(
            "CREATE EXTENSION IF NOT EXISTS vector;",
            reverse_sql="DROP EXTENSION IF EXISTS vector;",
        )
    ]
```

- [ ] **Step 4: Levantar y migrar**

```bash
docker compose up -d db
docker compose exec db psql -U citeguard -d citeguard -c "SELECT extname FROM pg_extension WHERE extname = 'vector';"
DATABASE_URL=postgres://citeguard:citeguard@localhost:5432/citeguard uv run python manage.py migrate
```

Expected: `vector` aparece en la consulta; `migrate` aplica `ingestion.0001_enable_vector` sin errores.

- [ ] **Step 5: Commit**

```bash
git add docker-compose.yml Dockerfile src/citeguard/features/ingestion/migrations
git commit -m "feat: add docker environment and pgvector extension migration"
```

---

### Task 5: Corpus AegisCloud — RFC-001..003 y POL-001 v1/v2

**Files:**
- Create: `corpus/RFC-001-auth-tokens.md`, `RFC-002-rate-limiting.md`, `RFC-003-webhook-signing.md`
- Create: `corpus/POL-001-data-retention-v1.md`, `POL-001-data-retention-v2.md`

Formato obligatorio (ejemplo de cabecera):

```markdown
---
doc_id: RFC-001
title: Token de autenticación Aegis
version: "1.0"
status: active
effective_date: 2026-01-15
category: security
tags: [auth, tokens, oauth]
---

# RFC-001 — Token de autenticación Aegis
```

Contenido mínimo por documento:
- **RFC-001:** formato del token, TTL exacto (`900` segundos), algoritmo, cabecera `Authorization: Bearer`, código `ERR_AUTH_4011`, tabla de TTL por tipo de cliente.
- **RFC-002:** límites por plan y región, cabeceras `X-RateLimit-Limit`/`X-RateLimit-Remaining`, código `ERR_RL_4291`, tabla con valores distintos por región (us-east, eu-west, ap-south).
- **RFC-003:** firma HMAC-SHA256, cabecera `X-Aegis-Sig-256`, ventana de tolerancia `300` segundos, código `ERR_SIG_4003`.
- **POL-001 v1:** `status: deprecated`, retención `90` días, `effective_date` antigua, nota de sustitución por v2.
- **POL-001 v2:** `status: active`, retención `365` días, remite explícitamente a `RFC-004` (cifrado) y `SLA-002` (borrado), excepciones legales y tabla de retención por región.

Reglas: español técnico, sin lorem ipsum, cifras coherentes entre docs, cada archivo entre 40 y 120 líneas.

- [ ] **Step 1: Escribir los 5 documentos**
- [ ] **Step 2: Validar frontmatter y cross-refs**

```bash
uv run python - <<'PY'
from pathlib import Path
import yaml
files = sorted(Path("corpus").glob("*.md"))
assert len(files) == 5, files
ids = []
for f in files:
    head = f.read_text().split("---")[1]
    meta = yaml.safe_load(head)
    for key in ("doc_id", "title", "version", "status", "effective_date", "category", "tags"):
        assert key in meta, (f, key)
    ids.append((meta["doc_id"], meta["version"]))
assert ("POL-001", "1.0") in ids and ("POL-001", "2.0") in ids
print("ok", len(files))
PY
```

Expected: `ok 5`.

- [ ] **Step 3: Commit**

```bash
git add corpus
git commit -m "docs: add corpus rfc-001..003 and pol-001 versions"
```

---

### Task 6: Corpus — RFC-004..006 y POL-002 v1/v2

**Files:**
- Create: `corpus/RFC-004-encryption-at-rest.md`, `RFC-005-audit-logging.md`, `RFC-006-key-rotation.md`
- Create: `corpus/POL-002-access-control-v1.md`, `POL-002-access-control-v2.md`

Contenido mínimo:
- **RFC-004:** AES-256-GCM, rotación de claves, remite a `RFC-006`, retención de material cifrado.
- **RFC-005:** eventos auditables, retención de logs `180` días, formato JSON, código `ERR_AUDIT_5002`, tabla de eventos por severidad.
- **RFC-006:** rotación cada `90` días, ventana de solapamiento `7` días, procedimiento y rollback; remite a `RFC-004`.
- **POL-002 v1:** `deprecated`, MFA opcional, roles básicos.
- **POL-002 v2:** `active`, MFA obligatorio para admins, remite a `RFC-002` (límites) y `RFC-005` (auditoría), tabla de roles/permisos.

- [ ] **Step 1: Escribir los 5 documentos**
- [ ] **Step 2: Validar (mismo script, esperando `ok 10`)**
- [ ] **Step 3: Commit** `docs: add corpus rfc-004..006 and pol-002 versions`

---

### Task 7: Corpus — SLA, ADR, SEC y guía (8 docs) hasta 18

**Files:**
- Create: `corpus/SLA-001-uptime.md`, `SLA-002-data-deletion.md`
- Create: `corpus/ADR-001-hybrid-search.md`, `ADR-002-signed-webhooks.md`, `ADR-003-audit-store.md`
- Create: `corpus/SEC-001-incident-response.md`, `SEC-002-secrets-management.md`
- Create: `corpus/GUIDE-001-platform-onboarding.md`

Contenido mínimo:
- **SLA-001:** disponibilidad `99.95%` mensual, créditos por caída, tabla por tier.
- **SLA-002:** borrado en `30` días tras baja, remite a `RFC-004` y `POL-001`, excepción legal `90` días.
- **ADR-001:** decisión de búsqueda híbrida, alternativas descartadas, remite a `RFC-002`.
- **ADR-002:** decisión de webhooks firmados, remite a `RFC-003`.
- **ADR-003:** almacén de auditoría, remite a `RFC-005`.
- **SEC-001:** severidades, tiempos de respuesta, tabla de escalado.
- **SEC-002:** gestión de secretos, rotación, prohibición de secretos en repo.
- **GUIDE-001:** onboarding, enlaces a `RFC-001`, `SLA-001`, `SEC-002`.

Total: 18 archivos; al menos 4 cross-refs únicas entre `RFC/POL/SLA/ADR`.

- [ ] **Step 1: Escribir los 8 documentos**
- [ ] **Step 2: Validar total y cross-refs**

```bash
uv run python - <<'PY'
import re
from pathlib import Path
import yaml
files = sorted(Path("corpus").glob("*.md"))
assert len(files) == 18, len(files)
refs = set()
ids = set()
for f in files:
    text = f.read_text()
    meta = yaml.safe_load(text.split("---")[1])
    ids.add(meta["doc_id"])
    refs.update(re.findall(r"\b(?:RFC|POL|SLA|ADR)-\d{3}\b", text))
assert len(refs - ids) >= 4, refs - ids
print("ok", len(files), "refs", len(refs - ids))
PY
```

Expected: `ok 18 refs >= 4`.

- [ ] **Step 3: Commit** `docs: complete aegiscloud corpus with 18 documents`

---

### Task 8: `core/contracts.py`

**Files:**
- Create: `src/citeguard/core/__init__.py`, `src/citeguard/core/contracts.py`
- Test: `tests/unit/test_contracts.py`

- [ ] **Step 1: Test que falla**

```python
import pytest
from pydantic import ValidationError

from citeguard.core.contracts import (
    AttributedClaim,
    CitationRef,
    QueryPlan,
    SearchFilters,
    SubQuery,
)


def test_citation_requires_minimum_quote_length():
    with pytest.raises(ValidationError):
        CitationRef(chunk_id="00000000-0000-0000-0000-000000000001", verbatim_quote="short")


def test_claim_requires_at_least_one_citation():
    with pytest.raises(ValidationError):
        AttributedClaim(claim_id="c1", statement="A valid statement here", citations=[])


def test_query_plan_rejects_more_than_four_subqueries():
    sub = SubQuery(subquery_id="s1", semantic_query="retention policy")
    with pytest.raises(ValidationError):
        QueryPlan(subqueries=[sub] * 5, rationale="too many subqueries")


def test_contracts_are_frozen():
    filters = SearchFilters()
    with pytest.raises(ValidationError):
        filters.category = "security"
```

- [ ] **Step 2: Ejecutar y ver fallo**

Run: `uv run pytest tests/unit/test_contracts.py -v`
Expected: FAIL por `ModuleNotFoundError`.

- [ ] **Step 3: Implementar contratos**

Copiar íntegros los modelos de `docs/02-architecture.md` §4, más:

```python
class ClaimStatus(StrEnum):
    PENDING_VOTING = "pending_voting"
    VERIFIED = "verified"
    REJECTED_UNGROUNDED = "rejected_ungrounded"
    REJECTED_BY_VOTING = "rejected_by_voting"


class DocumentMeta(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    doc_id: str = Field(pattern=r"^(?:RFC|POL|SLA|ADR|SEC|GUIDE)-\d{3}$")
    title: str = Field(min_length=1, max_length=255)
    version: str = Field(min_length=1, max_length=32)
    status: DocumentStatus
    effective_date: date | None = None
    category: str = Field(min_length=1, max_length=64)
    tags: list[str] = Field(default_factory=list)


class ChunkDraft(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    chunk_index: int = Field(ge=0)
    section_path: str = Field(min_length=1, max_length=512)
    content: str = Field(min_length=1)
```

- [ ] **Step 4: Verificar**

Run: `uv run pytest tests/unit/test_contracts.py -v`
Expected: 4 PASS.

- [ ] **Step 5: Commit** `feat: add immutable core contracts`

---

### Task 9: `core/chunker.py`

**Files:**
- Create: `src/citeguard/core/chunker.py`
- Test: `tests/unit/test_chunker.py`, `tests/unit/test_corpus_contract.py`

- [ ] **Step 1: Tests que fallan**

Casos obligatorios:
```python
from pathlib import Path

import pytest

from citeguard.core.chunker import chunk_markdown, parse_frontmatter
from citeguard.core.cross_refs import extract_cross_references
from citeguard.core.contracts import DocumentStatus

SAMPLE = """---
doc_id: RFC-900
title: Sample
version: "1.0"
status: active
effective_date: 2026-01-01
category: test
tags: [sample]
---

# RFC-900 — Sample

Intro paragraph.

## Limits

| Region | Limit |
| --- | --- |
| us-east | 10 |
| eu-west | 20 |

```python
print("keep me whole")
```

## Exceptions

Short text.
"""


def test_parse_frontmatter_validates_required_fields():
    meta, body = parse_frontmatter(SAMPLE)
    assert meta.doc_id == "RFC-900"
    assert meta.status is DocumentStatus.ACTIVE
    assert body.lstrip().startswith("# RFC-900")


def test_parse_frontmatter_reports_missing_field():
    broken = SAMPLE.replace("category: test\n", "")
    with pytest.raises(ValueError, match="category"):
        parse_frontmatter(broken)


def test_section_path_tracks_headings():
    chunks = chunk_markdown(SAMPLE, "RFC-900")
    assert any(c.section_path == "RFC-900 > Limits" for c in chunks)
    assert any(c.section_path == "RFC-900 > Exceptions" for c in chunks)


def test_table_and_code_fence_are_never_split():
    chunks = chunk_markdown(SAMPLE, "RFC-900", target_chars=80)
    table_chunks = [c for c in chunks if "| Region | Limit |" in c.content]
    assert len(table_chunks) == 1
    assert "| eu-west | 20 |" in table_chunks[0].content
    code_chunks = [c for c in chunks if 'print("keep me whole")' in c.content]
    assert len(code_chunks) == 1
    assert "```python" in code_chunks[0].content


def test_corpus_has_18_valid_documents():
    root = Path(__file__).resolve().parents[2] / "corpus"
    files = sorted(root.glob("*.md"))
    assert len(files) == 18
    seen = set()
    refs = set()
    for path in files:
        meta, body = parse_frontmatter(path.read_text())
        assert (meta.doc_id, meta.version) not in seen
        seen.add((meta.doc_id, meta.version))
        refs.update(extract_cross_references(body, {meta.doc_id}))
    assert len(refs) >= 4
```

- [ ] **Step 2: Ejecutar y ver fallo**

Run: `uv run pytest tests/unit/test_chunker.py tests/unit/test_corpus_contract.py -v`
Expected: FAIL por `ModuleNotFoundError` (cross_refs se implementa en Task 11; crear el import después o ejecutar solo chunker).

- [ ] **Step 3: Implementar**

```python
HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$")
FENCE = "```"
REQUIRED_FIELDS = {"doc_id", "title", "version", "status", "effective_date", "category", "tags"}


def parse_frontmatter(text: str) -> tuple[DocumentMeta, str]:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing YAML frontmatter")
    import yaml
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        raise ValueError("unterminated YAML frontmatter")
    raw = yaml.safe_load("".join(lines[1:end])) or {}
    missing = REQUIRED_FIELDS - raw.keys()
    if missing:
        raise ValueError(f"missing frontmatter fields: {sorted(missing)}")
    return DocumentMeta.model_validate(raw), "".join(lines[end + 1 :])


def chunk_markdown(
    body: str,
    doc_id: str,
    target_chars: int = 1100,
    overlap_chars: int = 150,
) -> list[ChunkDraft]:
    ...
```

Implementación completa: agrupar líneas en bloques por sección (encabezados `#`..`###` actualizan pila; una línea en blanco cierra bloque; dentro de fence ```` ``` ```` no se corta por líneas en blanco), empaquetar bloques por sección sin superar `target_chars` salvo bloque único mayor, y solapar solo el final del último párrafo (nunca tablas ni fences). `section_path = " > ".join([doc_id, *headings])`. Índice global `chunk_index`.

- [ ] **Step 4: Verificar**

Run: `uv run pytest tests/unit/test_chunker.py -v`
Expected: 5 PASS (el test de corpus puede esperar a Task 11).

- [ ] **Step 5: Commit** `feat: add structural markdown chunker`

---

### Task 10: `core/rrf.py`

**Files:**
- Create: `src/citeguard/core/rrf.py`
- Test: `tests/unit/test_rrf.py`

- [ ] **Step 1: Tests**

```python
from uuid import UUID

from citeguard.core.contracts import DocumentStatus, RetrievedChunk
from citeguard.core.rrf import consolidate_evidence_pool, reciprocal_rank_fusion


def chunk(chunk_id: str, content: str = "x", score: float = 0.0) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=UUID(chunk_id),
        doc_id="RFC-001",
        title="t",
        version="1.0",
        status=DocumentStatus.ACTIVE,
        section_path="RFC-001 > s",
        content=content,
        rrf_score=score,
    )


A = "00000000-0000-0000-0000-00000000000a"
B = "00000000-0000-0000-0000-00000000000b"
C = "00000000-0000-0000-0000-00000000000c"


def test_fusion_order_and_scores():
    result = reciprocal_rank_fusion([chunk(A), chunk(B)], [chunk(B), chunk(C)], top_k=3)
    assert [str(c.chunk_id) for c in result] == [B, A, C]
    assert result[0].rrf_score > result[1].rrf_score > result[2].rrf_score


def test_fusion_is_deterministic_on_ties():
    one = reciprocal_rank_fusion([chunk(A)], [chunk(B)], top_k=2)
    two = reciprocal_rank_fusion([chunk(A)], [chunk(B)], top_k=2)
    assert [c.chunk_id for c in one] == [c.chunk_id for c in two]


def test_consolidation_deduplicates_and_caps_chars():
    pool = consolidate_evidence_pool([[chunk(A, "a" * 10, 0.5)], [chunk(A, "a" * 10, 0.7)], [chunk(B, "b" * 10, 0.1)]], max_chars=15)
    assert [str(c.chunk_id) for c in pool] == [A]
    assert pool[0].rrf_score == 1.2
```

- [ ] **Step 2: Verificar fallo** → `uv run pytest tests/unit/test_rrf.py -v` → FAIL.
- [ ] **Step 3: Implementar** `reciprocal_rank_fusion` (score `sum(1/(60+rank))`, dedupe por `chunk_id`, orden `(-score, str(chunk_id))`, `top_k`) y `consolidate_evidence_pool` (suma de scores por chunk, orden estable, corte acumulado por `len(content)`).
- [ ] **Step 4: Verificar** → 3 PASS.
- [ ] **Step 5: Commit** `feat: add reciprocal rank fusion and evidence consolidation`

---

### Task 11: `core/cross_refs.py`

**Files:**
- Create: `src/citeguard/core/cross_refs.py`
- Test: `tests/unit/test_cross_refs.py`

- [ ] **Step 1: Test**

```python
from citeguard.core.cross_refs import extract_cross_references


def test_extracts_unique_references_in_order_excluding_known():
    text = "See RFC-004 first, then POL-001. RFC-004 again; SEC-001 is not a ref."
    assert extract_cross_references(text, {"POL-001"}) == ["RFC-004"]


def test_requires_three_digits():
    assert extract_cross_references("RFC-12 and RFC-1234", set()) == []
```

- [ ] **Step 2: Fallo** → FAIL.
- [ ] **Step 3: Implementar** con `re.compile(r"\b(?:RFC|POL|SLA|ADR)-\d{3}\b")`, orden de aparición, sin duplicados, excluyendo `exclude_doc_ids`.
- [ ] **Step 4: PASS.**
- [ ] **Step 5: Commit** `feat: add deterministic cross-reference extraction`

---

### Task 12: `core/citation_verifier.py`

**Files:**
- Create: `src/citeguard/core/citation_verifier.py`
- Test: `tests/unit/test_citation_verifier.py`

- [ ] **Step 1: Tests**

```python
from uuid import UUID

from citeguard.core.citation_verifier import verify_literal_citations
from citeguard.core.contracts import (
    AttributedClaim,
    CitationRef,
    ClaimStatus,
    DocumentStatus,
    RetrievedChunk,
)

CHUNK_ID = UUID("00000000-0000-0000-0000-000000000001")
POOL = {
    CHUNK_ID: RetrievedChunk(
        chunk_id=CHUNK_ID,
        doc_id="POL-001",
        title="Retention",
        version="2.0",
        status=DocumentStatus.ACTIVE,
        section_path="POL-001 > Retention",
        content="Retention period is 365 days for active policies.",
        rrf_score=1.0,
    )
}


def claim(quote: str, chunk_id: UUID = CHUNK_ID) -> AttributedClaim:
    return AttributedClaim(
        claim_id="c1",
        statement="Retention is 365 days.",
        citations=[CitationRef(chunk_id=chunk_id, verbatim_quote=quote)],
    )


def test_exact_quote_passes_to_pending_voting():
    [audited] = verify_literal_citations([claim("Retention period is 365 days")], POOL)
    assert audited.status is ClaimStatus.PENDING_VOTING
    assert audited.fabricated_citations == []


def test_one_altered_word_is_fabricated():
    [audited] = verify_literal_citations([claim("Retention period is 360 days")], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert len(audited.fabricated_citations) == 1


def test_whitespace_differences_are_normalized():
    [audited] = verify_literal_citations([claim("Retention period is\n  365 days")], POOL)
    assert audited.status is ClaimStatus.PENDING_VOTING


def test_short_quote_is_rejected():
    [audited] = verify_literal_citations([claim("365 days")], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED


def test_unknown_chunk_is_rejected():
    other = UUID("00000000-0000-0000-0000-000000000002")
    [audited] = verify_literal_citations([claim("Retention period is 365 days", other)], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
```

- [ ] **Step 2: Fallo.**
- [ ] **Step 3: Implementar** `normalize_whitespace` y `verify_literal_citations`: por cita, válida si `chunk_id in pool`, `len(quote) >= 15` y `normalize(quote) in normalize(chunk.content)`; llenar `valid_citations`/`fabricated_citations`; `PENDING_VOTING` si hay >= 1 válida, si no `REJECTED_UNGROUNDED`.
- [ ] **Step 4: PASS.**
- [ ] **Step 5: Commit** `feat: add deterministic literal citation gate`

---

### Task 13: `core/voting_rules.py`

**Files:**
- Create: `src/citeguard/core/voting_rules.py`
- Test: `tests/unit/test_voting_rules.py`

- [ ] **Step 1: Tests**

```python
from citeguard.core.contracts import (
    AuditedClaim,
    ClaimStatus,
    ClaimVote,
    ResearchStatus,
    VerifierBallot,
    VoteVerdict,
)
from citeguard.core.voting_rules import resolve_research_status, resolve_voting_consensus


def audit(claim_id: str) -> AuditedClaim:
    return AuditedClaim(claim_id=claim_id, statement="A statement here", status=ClaimStatus.PENDING_VOTING)


def ballot(claim_id: str, verdict: VoteVerdict) -> VerifierBallot:
    return VerifierBallot(votes=[ClaimVote(claim_id=claim_id, verdict=verdict, reason="because")])


def test_two_supported_and_zero_contradicted_is_verified():
    result = resolve_voting_consensus(
        [audit("c1")],
        {
            "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.SUPPORTED),
            "adversarial_skeptic": ballot("c1", VoteVerdict.UNSUPPORTED),
        },
    )
    assert result[0].status is ClaimStatus.VERIFIED


def test_one_contradicted_vetoes_the_claim():
    result = resolve_voting_consensus(
        [audit("c1")],
        {
            "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.CONTRADICTED),
            "adversarial_skeptic": ballot("c1", VoteVerdict.SUPPORTED),
        },
    )
    assert result[0].status is ClaimStatus.REJECTED_BY_VOTING


def test_status_resolution():
    verified = audit("c1").model_copy(update={"status": ClaimStatus.VERIFIED})
    rejected = audit("c2").model_copy(update={"status": ClaimStatus.REJECTED_BY_VOTING})
    assert resolve_research_status([verified], [], []) is ResearchStatus.ANSWERED
    assert resolve_research_status([verified], [rejected], []) is ResearchStatus.PARTIAL_ANSWER
    assert resolve_research_status([], [rejected], []) is ResearchStatus.INSUFFICIENT_EVIDENCE
```

- [ ] **Step 2: Fallo.**
- [ ] **Step 3: Implementar** consenso (`>= min_support` SUPPORTED y `0` CONTRADICTED → VERIFIED; resto REJECTED_BY_VOTING; conservar estado de claims ya resueltas) y estado final según spec §3.
- [ ] **Step 4: PASS.**
- [ ] **Step 5: Commit** `feat: add voting consensus rules`

---

### Task 14: `core/budget.py`

**Files:**
- Create: `src/citeguard/core/budget.py`
- Test: `tests/unit/test_budget.py`

- [ ] **Step 1: Tests**

```python
import pytest

from citeguard.core.budget import BudgetExceededError, BudgetTracker


def test_tracks_usage_and_blocks_excess():
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    budget.record_usage(prompt_tokens=40, completion_tokens=10, cost_usd=0.02)
    assert budget.used_tokens == 50
    assert budget.used_cost_usd == pytest.approx(0.02)
    with pytest.raises(BudgetExceededError):
        budget.check(additional_tokens=60)
    assert budget.used_tokens == 50  # el chequeo fallido no muta


def test_record_rejects_when_projected_exceeds():
    budget = BudgetTracker(max_tokens=10, max_cost_usd=1.0)
    with pytest.raises(BudgetExceededError):
        budget.record_usage(prompt_tokens=11, completion_tokens=0, cost_usd=0.0)
    assert budget.used_tokens == 0
```

- [ ] **Step 2: Fallo.**
- [ ] **Step 3: Implementar** `BudgetExceededError(Exception)`, `BudgetTracker` con `check(additional_tokens=0, additional_cost_usd=0.0)` y `record_usage(...)` que valida antes de mutar; propiedades `used_tokens`, `used_cost_usd`, `remaining_tokens`, `remaining_cost_usd`.
- [ ] **Step 4: PASS.**
- [ ] **Step 5: Commit** `feat: add deterministic budget tracker`

---

### Task 15: `core/prompts.py`

**Files:**
- Create: `src/citeguard/core/prompts.py`
- Test: `tests/unit/test_prompts.py`

- [ ] **Step 1: Tests**

```python
from citeguard.core.prompts import (
    build_grader_messages,
    build_planner_messages,
    build_synthesizer_messages,
    build_verifier_messages,
)
from citeguard.core.contracts import SubQuery


def test_planner_includes_question():
    messages = build_planner_messages("¿Qué retención aplica a POL-001?")
    assert messages[0]["role"] == "system"
    assert "POL-001" in messages[-1]["content"]


def test_each_verifier_has_a_distinct_profile():
    texts = {role: build_verifier_messages(role, "claim", "evidence")[0]["content"] for role in ("strict_entailment", "numeric_scope_auditor", "adversarial_skeptic")}
    assert len(set(texts.values())) == 3


def test_grader_and_synthesizer_include_payload():
    sub = SubQuery(subquery_id="s1", semantic_query="retention")
    assert "retention" in build_grader_messages(sub, "chunk text")[-1]["content"]
    assert "chunk text" in build_synthesizer_messages("question", "chunk text")[-1]["content"]
```

- [ ] **Step 2: Fallo.**
- [ ] **Step 3: Implementar** funciones puras que devuelven `list[dict[str, str]]` con system prompt específico (español técnico, instrucción de no inventar y exigir `chunk_id` + `verbatim_quote`) y user message con el payload serializado. Los tres verificadores deben diferir en su perfil (entailment, cifras/alcance, escepticismo adversarial).
- [ ] **Step 4: PASS.**
- [ ] **Step 5: Commit** `feat: add pure prompt builders`

---

### Task 16: Gate final de Fase 1

- [ ] **Step 1: Suite y cobertura**

```bash
uv run pytest tests/unit -v --cov=citeguard.core --cov-fail-under=95
```

Expected: todos PASS, cobertura >= 95%.

- [ ] **Step 2: Calidad**

```bash
uv run ruff check .
uv run ruff format --check .
uv run ty check
```

Expected: cero errores.

- [ ] **Step 3: Gate Fase 0 repetido**

```bash
docker compose up -d db
docker compose exec db psql -U citeguard -d citeguard -c "SELECT extname FROM pg_extension WHERE extname = 'vector';"
DATABASE_URL=postgres://citeguard:citeguard@localhost:5432/citeguard uv run python manage.py migrate --check
```

Expected: `vector` presente y migraciones al día.

- [ ] **Step 4: Commit final**

```bash
git add -A
git commit -m "test: verify phases 0-1 gates"
```

---

## Self-review checklist

- **Spec coverage:** Fase 0 (uv, Django, Docker/pgvector, corpus 18, extension migration, tooling) y Fase 1 (8 módulos core + tests + cobertura + gate) cubiertos. Fases 2-5 fuera de alcance por decisión.
- **Placeholders:** no hay TBD/TODO; los pasos que crean contenido largo referencian requisitos concretos y validación ejecutable.
- **Type consistency:** `AuditedClaim` usa `ClaimStatus.PENDING_VOTING`; `verify_literal_citations` devuelve `list[AuditedClaim]`; `resolve_voting_consensus` recibe y devuelve `AuditedClaim`; `RetrievedChunk.rrf_score` se reutiliza en RRF y consolidación.
- **Riesgo:** `ty` y `prek` pueden requerir ajustes de configuración menor; se resuelven dentro del gate sin desactivar chequeos.
