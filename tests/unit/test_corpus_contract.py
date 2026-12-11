"""Phase 0 corpus contract: 18 valid documents with internal cross-references."""

from pathlib import Path

from citeguard.core.chunker import parse_frontmatter
from citeguard.core.cross_refs import extract_cross_references

CORPUS_DIR = Path(__file__).resolve().parents[2] / "corpus"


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
