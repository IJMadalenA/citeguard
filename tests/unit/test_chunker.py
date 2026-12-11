"""Structural Markdown chunker tests (pure core, Phase 1)."""

import inspect
from itertools import pairwise

import pytest
from pydantic import ValidationError

from citeguard.core.chunker import chunk_markdown, parse_frontmatter, sha256_text
from citeguard.core.contracts import ChunkDraft, DocumentStatus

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

HIERARCHY = """# RFC-901 — Hierarchy

## Alpha

Alpha body text.

### Alpha Detail

Detail body text.

## Beta

Beta body text.
"""

FENCED = """# RFC-904 — Fence

## Code

```python
first = 1

second = 2
```

After block.
"""


def test_parse_frontmatter_returns_metadata_and_body() -> None:
    meta, body = parse_frontmatter(SAMPLE)
    assert meta.doc_id == "RFC-900"
    assert meta.title == "Sample"
    assert meta.version == "1.0"
    assert meta.status is DocumentStatus.ACTIVE
    assert meta.effective_date is not None
    assert meta.effective_date.isoformat() == "2026-01-01"
    assert body.lstrip().startswith("# RFC-900")


def test_parse_frontmatter_reports_missing_required_field() -> None:
    broken = SAMPLE.replace("category: test\n", "")
    with pytest.raises(ValueError, match="category"):
        parse_frontmatter(broken)


def test_parse_frontmatter_rejects_text_without_frontmatter() -> None:
    with pytest.raises(ValueError, match="frontmatter"):
        parse_frontmatter("# RFC-900 — No frontmatter\n")


def test_parse_frontmatter_rejects_unterminated_frontmatter() -> None:
    broken = SAMPLE.replace("tags: [sample]\n---\n", "tags: [sample]\n")
    with pytest.raises(ValueError, match="unterminated"):
        parse_frontmatter(broken)


def test_parse_frontmatter_rejects_invalid_doc_id() -> None:
    broken = SAMPLE.replace("doc_id: RFC-900", "doc_id: INVALID-900")
    with pytest.raises(ValidationError):
        parse_frontmatter(broken)


def test_parse_frontmatter_rejects_invalid_status() -> None:
    broken = SAMPLE.replace("status: active", "status: archived")
    with pytest.raises(ValidationError):
        parse_frontmatter(broken)


def test_chunk_markdown_strips_frontmatter_and_accepts_body() -> None:
    full_chunks = chunk_markdown(SAMPLE, "RFC-900")
    _, body = parse_frontmatter(SAMPLE)
    body_chunks = chunk_markdown(body, "RFC-900")

    def summary(chunks: list[ChunkDraft]) -> list[tuple[int, str, str]]:
        return [(c.chunk_index, c.section_path, c.content) for c in chunks]

    assert summary(full_chunks) == summary(body_chunks)
    assert all("doc_id: RFC-900" not in chunk.content for chunk in full_chunks)


def test_section_path_tracks_headings_and_pops_levels() -> None:
    chunks = chunk_markdown(HIERARCHY, "RFC-901")
    paths = {chunk.section_path for chunk in chunks}
    assert "RFC-901 > Alpha" in paths
    assert "RFC-901 > Alpha > Alpha Detail" in paths
    assert "RFC-901 > Beta" in paths
    assert all("Hierarchy" not in path for path in paths)


def test_table_and_fence_are_never_split() -> None:
    chunks = chunk_markdown(SAMPLE, "RFC-900", target_chars=80)

    table_chunks = [chunk for chunk in chunks if "| Region | Limit |" in chunk.content]
    assert len(table_chunks) == 1
    for line in (
        "| Region | Limit |",
        "| --- | --- |",
        "| us-east | 10 |",
        "| eu-west | 20 |",
    ):
        assert line in table_chunks[0].content

    code_chunks = [chunk for chunk in chunks if 'print("keep me whole")' in chunk.content]
    assert len(code_chunks) == 1
    code = code_chunks[0].content
    assert code.count("```") >= 2
    assert code.index("```python") < code.index('print("keep me whole")') < code.rindex("```")


def test_fenced_block_with_blank_lines_is_not_split() -> None:
    chunks = chunk_markdown(FENCED, "RFC-904", target_chars=50)
    code_chunks = [chunk for chunk in chunks if "second = 2" in chunk.content]
    assert len(code_chunks) == 1
    code = code_chunks[0].content
    assert "first = 1" in code
    assert "second = 2" in code
    assert code.count("```") >= 2


def test_long_section_splits_near_target_with_bounded_overlap() -> None:
    paragraphs = [f"PARA-{index:02d} " + ("dato " * 19).strip() for index in range(8)]
    text = "# RFC-902 — Long\n\n## Body\n\n" + "\n\n".join(paragraphs) + "\n"
    target_chars = 150
    overlap_chars = 25

    chunks = chunk_markdown(
        text,
        "RFC-902",
        target_chars=target_chars,
        overlap_chars=overlap_chars,
    )

    assert len(chunks) > 1
    assert all(len(chunk.content) <= target_chars + overlap_chars for chunk in chunks)
    assert max(len(chunk.content) for chunk in chunks) >= target_chars - overlap_chars
    for paragraph in paragraphs:
        assert any(paragraph in chunk.content for chunk in chunks)

    def suffix_prefix_overlap(left: str, right: str) -> int:
        limit = min(len(left), len(right), overlap_chars)
        for size in range(limit, 0, -1):
            if left.endswith(right[:size]):
                return size
        return 0

    overlaps = [
        suffix_prefix_overlap(left.content, right.content) for left, right in pairwise(chunks)
    ]
    assert all(size <= overlap_chars for size in overlaps)
    assert any(size > 0 for size in overlaps)


def test_single_oversized_block_is_kept_whole() -> None:
    block = "Z" * 500
    text = "# RFC-903 — Big\n\n## Block\n\n" + block + "\n"
    chunks = chunk_markdown(text, "RFC-903", target_chars=100)
    block_chunks = [chunk for chunk in chunks if block in chunk.content]
    assert len(block_chunks) == 1
    assert block_chunks[0].content.count(block) == 1


def test_chunk_markdown_signature_exposes_max_block_chars_default() -> None:
    signature = inspect.signature(chunk_markdown)
    assert "max_block_chars" in signature.parameters
    assert signature.parameters["max_block_chars"].default == 8000


def test_oversized_block_error_reports_section_path_and_block_size() -> None:
    block = "Z" * 8001
    text = "# RFC-900 — Big\n\n## Big\n\n" + block + "\n"
    with pytest.raises(ValueError) as exc_info:
        chunk_markdown(text, "RFC-900")
    message = str(exc_info.value)
    assert "RFC-900 > Big" in message
    assert "8001" in message


@pytest.mark.parametrize("target_chars", [0, -1])
def test_chunk_markdown_rejects_non_positive_target_chars(target_chars: int) -> None:
    with pytest.raises(ValueError):
        chunk_markdown("A paragraph.", "RFC-001", target_chars=target_chars)


def test_chunk_markdown_rejects_negative_overlap_chars() -> None:
    with pytest.raises(ValueError):
        chunk_markdown("A paragraph.", "RFC-001", overlap_chars=-1)


def test_chunk_markdown_rejects_individual_block_over_default_max_block_chars() -> None:
    block = "Z" * 8001
    text = "# RFC-905 — Huge\n\n## Block\n\n" + block + "\n"
    with pytest.raises(ValueError):
        chunk_markdown(text, "RFC-905", target_chars=100)


def test_chunk_markdown_accepts_individual_block_at_default_max_block_chars_boundary() -> None:
    block = "Z" * 8000
    text = "# RFC-906 — Boundary\n\n## Block\n\n" + block + "\n"
    chunks = chunk_markdown(text, "RFC-906", target_chars=100)
    assert len(chunks) == 1
    assert chunks[0].content == block


def test_chunk_indices_are_global_and_sequential() -> None:
    chunks = chunk_markdown(SAMPLE, "RFC-900", target_chars=80)
    assert len(chunks) > 1
    assert [chunk.chunk_index for chunk in chunks] == list(range(len(chunks)))
    assert all(chunk.section_path for chunk in chunks)
    assert all(chunk.content for chunk in chunks)


def test_empty_or_heading_only_body_returns_no_chunks() -> None:
    assert chunk_markdown("", "RFC-900") == []
    assert chunk_markdown("   \n\n", "RFC-900") == []
    assert chunk_markdown("# RFC-900 — Only heading\n", "RFC-900") == []
    assert chunk_markdown("# RFC-900 — Only heading\n\n## Empty section\n", "RFC-900") == []


def test_sha256_text_matches_known_vectors() -> None:
    assert sha256_text("abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert sha256_text("") == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def test_large_table_is_never_split() -> None:
    header = "| key | value |"
    separator = "| --- | --- |"
    rows = [f"| row-{index:03d} | value-{index:03d} |" for index in range(60)]
    table = "\n".join([header, separator, *rows])

    chunks = chunk_markdown(table, "RFC-001", target_chars=100)

    assert len(chunks) == 1
    assert chunks[0].content == table
    assert chunks[0].content.count("| row-") == 60
    for line in table.splitlines():
        assert line in chunks[0].content


def test_large_fence_is_never_split() -> None:
    code_lines = [f"line_{index} = {index}" for index in range(40)]
    fence = "```python\n" + "\n".join(code_lines) + "\n```"

    chunks = chunk_markdown(fence, "RFC-001", target_chars=100)

    assert len(chunks) == 1
    assert chunks[0].content == fence
    assert chunks[0].content.count("```") == 2


@pytest.mark.parametrize("text", ["---\n42\n---\n", "---\n[1, 2]\n---\n"])
def test_parse_frontmatter_rejects_non_mapping_root(text: str) -> None:
    with pytest.raises(ValueError):
        parse_frontmatter(text)


def test_parse_frontmatter_rejects_nul_byte() -> None:
    with pytest.raises(ValueError):
        parse_frontmatter("---\nkey: value\x00broken\n---\n")


def test_parse_frontmatter_error_messages_are_exact() -> None:
    with pytest.raises(ValueError) as exc_info:
        parse_frontmatter("# no frontmatter\n")
    assert str(exc_info.value) == "missing YAML frontmatter"

    with pytest.raises(ValueError) as exc_info:
        parse_frontmatter("---\ntitle: x\n")
    assert str(exc_info.value) == "unterminated YAML frontmatter"

    broken = SAMPLE.replace("category: test\n", "")
    with pytest.raises(ValueError) as exc_info:
        parse_frontmatter(broken)
    assert str(exc_info.value) == "missing required frontmatter fields: ['category']"
