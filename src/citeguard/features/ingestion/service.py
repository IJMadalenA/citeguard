"""Idempotent ingestion of a Markdown corpus into documents and chunks."""

from dataclasses import dataclass, field
from pathlib import Path

from asgiref.sync import sync_to_async

from citeguard.core.chunker import chunk_markdown, parse_frontmatter, sha256_text
from citeguard.features.ingestion import repository
from citeguard.infra.protocols import EmbeddingProvider

MAX_DOCUMENT_BYTES = 1_048_576
MAX_FRONTMATTER_BYTES = 16_384
MAX_TAGS = 20
EMBEDDING_BATCH_SIZE = 64


class IngestionError(Exception):
    """Base class for ingestion failures."""


class IngestionPathError(IngestionError):
    """The candidate path is unsafe or unsupported."""


class DocumentTooLargeError(IngestionError):
    """The document exceeds the byte limit."""


class FrontmatterTooLargeError(IngestionError):
    """The frontmatter block exceeds the byte limit."""


class TooManyTagsError(IngestionError):
    """The document declares too many tags."""


def resolve_document_path(root: Path, candidate: Path) -> Path:
    """Validate a Markdown path inside root and return its resolved form."""
    resolved_root = root.resolve(strict=True)
    if candidate.is_symlink():
        raise IngestionPathError(f"symlinks are not allowed: {candidate}")
    resolved = candidate.resolve(strict=True)
    if not resolved.is_relative_to(resolved_root):
        raise IngestionPathError(f"path escapes corpus root: {candidate}")
    if resolved.suffix.lower() != ".md":
        raise IngestionPathError(f"unsupported extension: {resolved.suffix}")
    if resolved.stat().st_size > MAX_DOCUMENT_BYTES:
        raise DocumentTooLargeError(f"{resolved} exceeds {MAX_DOCUMENT_BYTES} bytes")
    return resolved


def _frontmatter_size(text: str) -> int:
    """Return the UTF-8 byte size of the block between the two frontmatter fences."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return 0
    end = next((index for index in range(1, len(lines)) if lines[index].strip() == "---"), None)
    if end is None:
        return 0
    return len("".join(lines[1:end]).encode("utf-8"))


@dataclass(slots=True)
class IngestionReport:
    """Counters and embedded texts produced by one ingestion pass."""

    documents_seen: int = 0
    created: int = 0
    updated: int = 0
    skipped: int = 0
    chunks_written: int = 0
    embedded_texts: list[str] = field(default_factory=list)


class IngestionService:
    """Ingest a directory of Markdown documents idempotently."""

    def __init__(self, embeddings: EmbeddingProvider) -> None:
        self._embeddings = embeddings

    async def ingest_path(self, root: Path) -> IngestionReport:
        report = IngestionReport()
        for candidate in sorted(root.glob("*.md")):
            document_path = resolve_document_path(root, candidate)
            text = document_path.read_bytes().decode("utf-8")
            if _frontmatter_size(text) > MAX_FRONTMATTER_BYTES:
                raise FrontmatterTooLargeError(f"{document_path} frontmatter exceeds limit")
            meta, body = parse_frontmatter(text)
            if len(meta.tags) > MAX_TAGS:
                raise TooManyTagsError(f"{document_path} declares more than {MAX_TAGS} tags")
            report.documents_seen += 1

            source_path = str(document_path)
            content_sha256 = sha256_text(text)
            stored_sha = await sync_to_async(repository.get_document_sha)(source_path)
            if stored_sha == content_sha256:
                report.skipped += 1
                continue

            drafts = chunk_markdown(body, meta.doc_id)
            texts = [draft.content for draft in drafts]
            vectors: list[list[float]] = []
            for start in range(0, len(texts), EMBEDDING_BATCH_SIZE):
                batch = texts[start : start + EMBEDDING_BATCH_SIZE]
                vectors.extend(await self._embeddings.embed(batch))

            created = await sync_to_async(repository.persist_document)(
                meta, source_path, content_sha256, drafts, vectors
            )
            if created:
                report.created += 1
            else:
                report.updated += 1
            report.chunks_written += len(drafts)
            report.embedded_texts.extend(texts)
        return report
