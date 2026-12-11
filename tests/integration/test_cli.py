"""CLI integration tests (Phase 4, Task 6)."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from citeguard.cli.main import app
from psycopg.conninfo import make_conninfo
from typer.testing import CliRunner

from citeguard.config.container import reset_container

pytestmark = pytest.mark.django_db(transaction=True)


def _test_database_dsn() -> str:
    """Build a DSN for the database pytest-django is currently using."""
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


@pytest.fixture(autouse=True)
def cli_environment(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Point the CLI container at the test database and the fake provider."""
    dsn = _test_database_dsn()
    monkeypatch.setenv("DATABASE_URL", dsn)
    monkeypatch.setenv("DATABASE_ADMIN_URL", dsn)
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    reset_container()
    yield
    reset_container()


def _ingest_real_corpus(corpus_root: Path) -> None:
    result = CliRunner().invoke(app, ["ingest", str(corpus_root), "--provider", "fake"])
    assert result.exit_code == 0, result.output


def test_ingest_reports_created_then_skips_unchanged_documents(
    sample_docs: Path,
) -> None:
    first = CliRunner().invoke(app, ["ingest", str(sample_docs), "--provider", "fake"])
    second = CliRunner().invoke(app, ["ingest", str(sample_docs), "--provider", "fake"])

    assert first.exit_code == 0, first.output
    assert "created=2" in first.output
    assert second.exit_code == 0, second.output
    assert "skipped=2" in second.output


def test_search_finds_rate_limit_error_in_real_corpus(corpus_root: Path) -> None:
    _ingest_real_corpus(corpus_root)

    result = CliRunner().invoke(app, ["search", "ERR_RL_4291"])

    assert result.exit_code == 0, result.output
    assert "RFC-002" in result.output


def test_ask_answers_retention_question_with_citations(corpus_root: Path) -> None:
    _ingest_real_corpus(corpus_root)

    result = CliRunner().invoke(
        app,
        ["ask", "¿Qué retención aplica POL-001?", "--provider", "fake"],
    )

    assert result.exit_code == 0, result.output
    output = result.output
    assert "answered" in output or "partial_answer" in output
    assert any(source in output for source in ("POL-001", "RFC", "SLA"))
    assert "Traceback" not in output


def test_ask_without_evidence_exits_with_insufficient_evidence() -> None:
    result = CliRunner().invoke(
        app,
        ["ask", "pregunta sin evidencia", "--provider", "fake"],
    )

    assert result.exit_code == 1, result.output
    assert "INSUFFICIENT_EVIDENCE" in result.output.upper()
    assert "Traceback" not in result.output


def test_eval_help_smoke_exits_zero() -> None:
    result = CliRunner().invoke(app, ["eval", "--help"])

    assert result.exit_code == 0, result.output
