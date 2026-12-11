"""Phase 0 corpus contract: 18 valid documents with internal cross-references."""

from pathlib import Path

from citeguard.core.chunker import parse_frontmatter
from citeguard.core.contracts import DocumentStatus
from citeguard.core.cross_refs import extract_cross_references

CORPUS_DIR = Path(__file__).resolve().parents[2] / "corpus"

REQUIRED_IDENTIFIERS = ("ERR_AUTH_4011", "ERR_RL_4291", "X-Aegis-Sig-256")


def corpus_files() -> list[Path]:
    return sorted(CORPUS_DIR.glob("*.md"))


def test_corpus_has_18_markdown_documents() -> None:
    assert CORPUS_DIR.is_dir()
    assert len(corpus_files()) == 18


def test_every_corpus_document_has_valid_required_frontmatter() -> None:
    files = corpus_files()
    assert len(files) == 18

    seen: set[tuple[str, str]] = set()
    for path in files:
        meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
        assert meta.doc_id
        assert meta.title.strip()
        assert meta.version.strip()
        assert meta.status is not None
        assert meta.effective_date is not None
        assert meta.category.strip()
        assert meta.tags
        assert body.strip()
        key = (meta.doc_id, meta.version)
        assert key not in seen, f"duplicate corpus document {key} in {path.name}"
        seen.add(key)

    assert len(seen) == 18


def test_corpus_cross_references_are_internal_and_at_least_four() -> None:
    documents: list[tuple[str, str]] = []
    known_doc_ids: set[str] = set()
    for path in corpus_files():
        meta, body = parse_frontmatter(path.read_text(encoding="utf-8"))
        documents.append((meta.doc_id, body))
        known_doc_ids.add(meta.doc_id)

    references: set[str] = set()
    for doc_id, body in documents:
        references.update(extract_cross_references(body, {doc_id}))

    assert len(references) >= 4
    assert references <= known_doc_ids


def test_every_deprecated_document_has_an_active_version_of_the_same_doc_id() -> None:
    active_doc_ids: set[str] = set()
    deprecated_doc_ids: set[str] = set()
    for path in corpus_files():
        meta, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
        if meta.status is DocumentStatus.ACTIVE:
            active_doc_ids.add(meta.doc_id)
        elif meta.status is DocumentStatus.DEPRECATED:
            deprecated_doc_ids.add(meta.doc_id)

    assert deprecated_doc_ids, "corpus should exercise deprecated versions"
    assert deprecated_doc_ids <= active_doc_ids


def test_corpus_contains_required_contract_identifiers() -> None:
    corpus_text = "\n".join(path.read_text(encoding="utf-8") for path in corpus_files())
    missing = [identifier for identifier in REQUIRED_IDENTIFIERS if identifier not in corpus_text]
    assert missing == []


def test_corpus_version_pairs_are_unique_per_doc_id() -> None:
    keys: list[tuple[str, str]] = []
    for path in corpus_files():
        meta, _ = parse_frontmatter(path.read_text(encoding="utf-8"))
        keys.append((meta.doc_id, meta.version))

    assert len(keys) == len(set(keys))


def test_corpus_retention_and_deletion_documents_contain_key_deadlines() -> None:
    # R8: short, unambiguous deadline tokens only; no long phrase assertions.
    pol_v2 = (CORPUS_DIR / "POL-001-data-retention-v2.md").read_text(encoding="utf-8")
    assert "30 días" in pol_v2
    assert "365 días" in pol_v2

    sla_002 = (CORPUS_DIR / "SLA-002-data-deletion.md").read_text(encoding="utf-8")
    assert "30 días" in sla_002
