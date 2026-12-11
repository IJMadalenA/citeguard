"""Least-privilege database role tests against the real database (Phase 2, Task 5)."""

import os
from pathlib import Path
from urllib.parse import quote, urlsplit, urlunsplit

import psycopg
import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]


def _dotenv_values() -> dict[str, str]:
    path = REPO_ROOT / ".env"
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        values[key.strip()] = value.strip().strip("'\"")
    return values


def build_app_dsn() -> str:
    """DSN for the least-privilege application role on the real database."""
    env = {**_dotenv_values(), **os.environ}
    if app_url := env.get("APP_DATABASE_URL"):
        return app_url

    admin_url = env.get("DATABASE_URL", "postgres://citeguard:citeguard@localhost:55432/citeguard")
    password = env.get("APP_DB_PASSWORD", "citeguard")
    admin = urlsplit(admin_url)
    netloc = f"citeguard_app:{quote(password, safe='')}@{admin.hostname}:{admin.port or 5432}"
    return urlunsplit((admin.scheme, netloc, admin.path, admin.query, admin.fragment))


@pytest.fixture
def app_conn():
    with psycopg.connect(build_app_dsn(), connect_timeout=5) as connection:
        yield connection


def test_app_role_is_not_superuser(app_conn):
    with app_conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT current_user, rolsuper, rolcreatedb, rolcreaterole
            FROM pg_roles
            WHERE rolname = current_user
            """
        )
        row = cursor.fetchone()

    assert row is not None
    assert row[0] == "citeguard_app"
    assert row[1] is False


def test_app_role_can_crud_ingestion_tables(app_conn):
    document_id = "00000000-0000-0000-0000-00000000a001"
    with app_conn.transaction(force_rollback=True), app_conn.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM ingestion_document")
        cursor.execute("SELECT count(*) FROM ingestion_documentchunk")
        cursor.execute(
            """
            INSERT INTO ingestion_document
                (id, doc_id, version, title, status, category, effective_date, tags,
                 source_path, content_sha256, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, NOW())
            """,
            (
                document_id,
                "RFC-999",
                "1.0",
                "Privilege probe",
                "active",
                "test",
                None,
                "[]",
                "tests/privilege-probe.md",
                "0" * 64,
            ),
        )
        cursor.execute(
            "UPDATE ingestion_document SET title = %s WHERE id = %s",
            ("Privilege probe updated", document_id),
        )
        assert cursor.rowcount == 1
        cursor.execute("DELETE FROM ingestion_document WHERE id = %s", (document_id,))
        assert cursor.rowcount == 1


def test_app_role_cannot_create_extension(app_conn):
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        app_conn.transaction(force_rollback=True),
    ):
        app_conn.execute("CREATE EXTENSION pg_trgm")


def test_app_role_cannot_copy_to_program(app_conn):
    with (
        pytest.raises(psycopg.errors.InsufficientPrivilege),
        app_conn.transaction(force_rollback=True),
    ):
        app_conn.execute("COPY (SELECT 1) TO PROGRAM 'true'")
