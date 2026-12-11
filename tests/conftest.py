"""Shared fixtures and helpers for the citeguard test suite."""

from __future__ import annotations

from pathlib import Path

import pytest
from psycopg.conninfo import make_conninfo

REPO_ROOT = Path(__file__).resolve().parents[1]
CORPUS_ROOT = REPO_ROOT / "corpus"

SAMPLE_DOC_ALPHA = """---
doc_id: RFC-900
title: Alpha ingestion contract
version: "1.0"
status: active
effective_date: 2026-01-01
category: test
tags: [alpha, ingestion]
---

# RFC-900 — Alpha ingestion contract

ALPHA-UNIQUE-TOKEN anchors the first document.

## 1. Scope

The alpha document describes deterministic ingestion for phase two.
"""

SAMPLE_DOC_BETA = """---
doc_id: RFC-901
title: Beta ingestion contract
version: "1.0"
status: active
effective_date: 2026-01-01
category: test
tags: [beta, ingestion]
---

# RFC-901 — Beta ingestion contract

BETA-UNIQUE-TOKEN anchors the second document.

## 1. Scope

The beta document exercises idempotent re-ingestion behaviour.
"""


def build_postgres_dsn() -> str:
    """Build a psycopg DSN for the database pytest-django currently uses."""
    from django.db import connection

    config = connection.settings_dict
    return make_conninfo(
        host=str(config["HOST"] or "127.0.0.1"),
        port=str(config["PORT"] or 5432),
        dbname=str(config["NAME"]),
        user=str(config["USER"]),
        password=str(config["PASSWORD"]),
        connect_timeout=5,
    )


@pytest.fixture
def postgres_dsn() -> str:
    """DSN pointing at the test database created by pytest-django."""
    return build_postgres_dsn()


@pytest.fixture(scope="session")
def corpus_root() -> Path:
    """The repository corpus used by integration fixtures."""
    assert CORPUS_ROOT.is_dir(), f"missing corpus directory: {CORPUS_ROOT}"
    assert list(CORPUS_ROOT.glob("*.md")), f"corpus directory is empty: {CORPUS_ROOT}"
    return CORPUS_ROOT


@pytest.fixture
def sample_docs(tmp_path: Path) -> Path:
    """Temporary corpus with two valid Markdown documents (7 frontmatter fields)."""
    root = tmp_path / "corpus"
    root.mkdir()
    (root / "RFC-900-alpha.md").write_text(SAMPLE_DOC_ALPHA, encoding="utf-8")
    (root / "RFC-901-beta.md").write_text(SAMPLE_DOC_BETA, encoding="utf-8")
    return root
