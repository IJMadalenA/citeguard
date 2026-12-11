"""Deterministic cross-reference extraction for the pure core."""

import re

CROSS_REF_RE = re.compile(r"\b(?:RFC|POL|SLA|ADR)-\d{3}\b")


def extract_cross_references(text: str, exclude_doc_ids: set[str]) -> list[str]:
    """Return unique document identifiers in order of appearance, excluding known ids."""
    references: list[str] = []
    seen: set[str] = set()
    for match in CROSS_REF_RE.finditer(text):
        reference = match.group(0)
        if reference in exclude_doc_ids or reference in seen:
            continue
        seen.add(reference)
        references.append(reference)
    return references
