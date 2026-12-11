"""Structural Markdown chunking for the pure core."""

import hashlib
import re

import yaml

from citeguard.core.contracts import ChunkDraft, DocumentMeta

HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$")
REQUIRED_FIELDS = ("doc_id", "title", "version", "status", "effective_date", "category", "tags")


def parse_frontmatter(text: str) -> tuple[DocumentMeta, str]:
    """Split a Markdown document into validated metadata and body."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise ValueError("missing YAML frontmatter")
    end = next((index for index in range(1, len(lines)) if lines[index].strip() == "---"), None)
    if end is None:
        raise ValueError("unterminated YAML frontmatter")
    try:
        data = yaml.safe_load("".join(lines[1:end]))
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML frontmatter: {exc}") from exc
    if data is None:
        raw: dict[str, object] = {}
    elif isinstance(data, dict):
        raw = data
    else:
        raise ValueError("frontmatter must be a YAML mapping")
    missing = [field for field in REQUIRED_FIELDS if field not in raw]
    if missing:
        raise ValueError(f"missing required frontmatter fields: {missing}")
    return DocumentMeta.model_validate(raw), "".join(lines[end + 1 :])


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _is_table(line: str) -> bool:
    return line.lstrip().startswith("|")


def _split_sections(body: str, doc_id: str) -> list[tuple[str, list[tuple[str, bool]]]]:
    """Group body blocks per heading path; the boolean marks regular paragraphs."""
    sections: list[tuple[str, list[tuple[str, bool]]]] = []
    headings: list[str] = []
    path = doc_id
    blocks: list[tuple[str, bool]] = []
    paragraph: list[str] = []
    table: list[str] = []
    fence: list[str] | None = None

    def flush() -> None:
        nonlocal paragraph, table
        if paragraph:
            blocks.append(("\n".join(paragraph), True))
            paragraph = []
        if table:
            blocks.append(("\n".join(table), False))
            table = []

    def close_section() -> None:
        nonlocal blocks
        flush()
        if blocks:
            sections.append((path, blocks))
            blocks = []

    for line in body.splitlines():
        if fence is not None:
            fence.append(line)
            if line.lstrip().startswith("```"):
                blocks.append(("\n".join(fence), False))
                fence = None
            continue
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        heading = HEADING_RE.match(stripped)
        if heading is not None:
            close_section()
            level = len(heading.group(1))
            headings = [] if level == 1 else [*headings[: level - 2], heading.group(2).strip()]
            path = " > ".join([doc_id, *headings])
            continue
        if line.lstrip().startswith("```"):
            flush()
            fence = [line]
            continue
        if _is_table(line):
            if not table:
                flush()
            table.append(line)
            continue
        if table:
            blocks.append(("\n".join(table), False))
            table = []
        paragraph.append(line)
    if fence is not None:
        blocks.append(("\n".join(fence), False))
    close_section()
    return sections


def chunk_markdown(
    text: str,
    doc_id: str,
    target_chars: int = 1100,
    overlap_chars: int = 150,
    max_block_chars: int = 8000,
) -> list[ChunkDraft]:
    """Split Markdown into paragraph-boundary chunks without breaking tables or fences."""
    if target_chars < 1:
        raise ValueError("target_chars must be positive")
    if overlap_chars < 0:
        raise ValueError("overlap_chars must be non-negative")
    body = text
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        _, body = parse_frontmatter(text)

    chunks: list[ChunkDraft] = []
    for path, blocks in _split_sections(body, doc_id):
        oversized = next((block for block, _ in blocks if len(block) > max_block_chars), None)
        if oversized is not None:
            raise ValueError(
                f"block in section '{path}' exceeds max_block_chars={max_block_chars} "
                f"(size={len(oversized)})"
            )
        carry = ""
        index = 0
        while index < len(blocks):
            selected: list[str] = []
            length = len(carry)
            while index < len(blocks):
                block, _ = blocks[index]
                addition = len(block) + (2 if selected else 0)
                if selected and length + addition > target_chars:
                    break
                selected.append(block)
                length += addition
                index += 1
                if length > target_chars:
                    break
            content = "\n\n".join([carry, *selected]) if carry else "\n\n".join(selected)
            chunks.append(ChunkDraft(chunk_index=len(chunks), section_path=path, content=content))
            last_block, last_is_regular = blocks[index - 1]
            carry = last_block[-overlap_chars:] if last_is_regular and overlap_chars > 0 else ""
    return chunks
