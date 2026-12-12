"""Portfolio documentation contract (Phase 5, Task 11)."""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_adrs_exist():
    for name in (
        "001-postgresql-single-engine-hybrid-rag.md",
        "002-deterministic-quote-gate-before-voting.md",
        "003-heterogeneous-verifier-profiles.md",
    ):
        path = REPO_ROOT / "docs" / "adr" / name
        assert path.is_file() and path.stat().st_size > 200


def test_readme_documents_architecture_quickstart_and_honesty():
    text = (REPO_ROOT / "README.md").read_text(encoding="utf-8").lower()
    assert "```mermaid" in text
    assert "citeguard ingest" in text
    assert "citeguard eval" in text
    assert "fake" in text and "openai" in text
