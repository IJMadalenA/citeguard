"""Deterministic cross-reference extraction tests."""

from citeguard.core.cross_refs import extract_cross_references


def test_extracts_unique_references_in_order_excluding_known() -> None:
    text = "See RFC-004 first, then POL-001. RFC-004 again; SEC-001 is not a ref."
    assert extract_cross_references(text, {"POL-001"}) == ["RFC-004"]


def test_requires_exactly_three_digits() -> None:
    assert extract_cross_references("RFC-12 and RFC-1234", set()) == []


def test_rejects_prefixed_or_suffixed_identifiers() -> None:
    text = "XRFC-001 RFC-001a"
    assert extract_cross_references(text, set()) == []


def test_supports_all_four_reference_prefixes_in_order() -> None:
    text = "ADR-003, RFC-002, SLA-001, POL-002, RFC-002"
    assert extract_cross_references(text, set()) == ["ADR-003", "RFC-002", "SLA-001", "POL-002"]


def test_does_not_extract_sec_or_guide_prefixes() -> None:
    text = "SEC-001 and GUIDE-001 are documents but not cross references; RFC-001 is."
    assert extract_cross_references(text, set()) == ["RFC-001"]


def test_excluding_every_reference_returns_empty() -> None:
    assert extract_cross_references("RFC-001 POL-001", {"RFC-001", "POL-001"}) == []
