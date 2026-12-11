"""Literal citation gate tests (deterministic, no network)."""

from uuid import UUID

import pytest

from citeguard.core.citation_verifier import normalize_whitespace, verify_literal_citations
from citeguard.core.contracts import (
    AttributedClaim,
    CitationRef,
    ClaimStatus,
    DocumentStatus,
    RetrievedChunk,
)

CHUNK_ID = UUID("00000000-0000-0000-0000-000000000001")
OTHER_CHUNK_ID = UUID("00000000-0000-0000-0000-000000000002")

POOL = {
    CHUNK_ID: RetrievedChunk(
        chunk_id=CHUNK_ID,
        doc_id="POL-001",
        title="Retention",
        version="2.0",
        status=DocumentStatus.ACTIVE,
        section_path="POL-001 > Retention",
        content="Retention period is 365 days for active policies.",
        rrf_score=1.0,
    )
}


def claim(quote: str, chunk_id: UUID = CHUNK_ID) -> AttributedClaim:
    return AttributedClaim(
        claim_id="c1",
        statement="Retention is 365 days.",
        citations=[CitationRef(chunk_id=chunk_id, verbatim_quote=quote)],
    )


def test_normalize_whitespace_collapses_runs() -> None:
    assert normalize_whitespace("  Retention\n\tperiod   is 365 days  ") == (
        "Retention period is 365 days"
    )
    assert normalize_whitespace("\n\n") == ""


def test_exact_quote_passes_to_pending_voting() -> None:
    [audited] = verify_literal_citations([claim("Retention period is 365 days")], POOL)
    assert audited.claim_id == "c1"
    assert audited.status is ClaimStatus.PENDING_VOTING
    assert len(audited.valid_citations) == 1
    assert audited.fabricated_citations == []


def test_quote_at_minimum_length_is_accepted() -> None:
    quote = "Retention perio"
    assert len(quote) == 15
    [audited] = verify_literal_citations([claim(quote)], POOL)
    assert audited.status is ClaimStatus.PENDING_VOTING
    assert len(audited.valid_citations) == 1


def test_one_altered_word_is_fabricated() -> None:
    [audited] = verify_literal_citations([claim("Retention period is 360 days")], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert audited.valid_citations == []
    assert len(audited.fabricated_citations) == 1


def test_whitespace_differences_are_normalized() -> None:
    [audited] = verify_literal_citations([claim("Retention period is\n  365 days")], POOL)
    assert audited.status is ClaimStatus.PENDING_VOTING
    assert len(audited.valid_citations) == 1


def test_unknown_chunk_is_rejected() -> None:
    [audited] = verify_literal_citations(
        [claim("Retention period is 365 days", OTHER_CHUNK_ID)],
        POOL,
    )
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert audited.fabricated_citations[0].chunk_id == OTHER_CHUNK_ID


def test_short_quote_bypassing_model_validation_is_rejected() -> None:
    short_ref = CitationRef.model_construct(chunk_id=CHUNK_ID, verbatim_quote="365 days")
    bypassed = AttributedClaim.model_construct(
        claim_id="c1",
        statement="Retention is 365 days.",
        citations=[short_ref],
    )
    [audited] = verify_literal_citations([bypassed], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert audited.valid_citations == []
    assert len(audited.fabricated_citations) == 1
    assert audited.fabricated_citations[0].verbatim_quote == "365 days"


def test_claim_without_citations_bypassing_model_validation_is_rejected() -> None:
    bypassed = AttributedClaim.model_construct(
        claim_id="c1",
        statement="Retention is 365 days.",
        citations=[],
    )
    [audited] = verify_literal_citations([bypassed], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert audited.valid_citations == []
    assert audited.fabricated_citations == []


def test_valid_and_fabricated_citations_coexist() -> None:
    mixed = AttributedClaim(
        claim_id="c1",
        statement="Retention is 365 days.",
        citations=[
            CitationRef(chunk_id=CHUNK_ID, verbatim_quote="Retention period is 365 days"),
            CitationRef(
                chunk_id=OTHER_CHUNK_ID,
                verbatim_quote="A fabricated quote over fifteen characters",
            ),
        ],
    )
    [audited] = verify_literal_citations([mixed], POOL)
    assert audited.status is ClaimStatus.PENDING_VOTING
    assert len(audited.valid_citations) == 1
    assert len(audited.fabricated_citations) == 1
    assert audited.fabricated_citations[0].chunk_id == OTHER_CHUNK_ID


def test_claims_are_processed_in_order() -> None:
    valid = claim("Retention period is 365 days")
    invalid = claim("Completely different sentence")
    audited = verify_literal_citations([valid, invalid], POOL)
    assert [item.claim_id for item in audited] == ["c1", "c1"]
    assert [item.status for item in audited] == [
        ClaimStatus.PENDING_VOTING,
        ClaimStatus.REJECTED_UNGROUNDED,
    ]


@pytest.mark.parametrize(
    "quote",
    [
        " " * 15,
        "\t\n" * 8,
    ],
)
def test_all_whitespace_quote_is_rejected_even_if_raw_length_reaches_minimum(quote: str) -> None:
    # A5 keeps the security guard: a quote that normalizes to the empty string
    # can never be a non-empty substring of any chunk.
    assert len(quote) >= 15
    [audited] = verify_literal_citations([claim(quote)], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert audited.valid_citations == []
    assert len(audited.fabricated_citations) == 1


def test_quote_below_fifteen_after_normalization_is_rejected_even_if_raw_is_fifteen() -> None:
    # R1: the >=15 gate applies to BOTH the raw quote and its normalized form.
    quote = "Retention" + " " * 6
    assert len(quote) == 15
    assert normalize_whitespace(quote) == "Retention"
    assert len(normalize_whitespace(quote)) == 9
    [audited] = verify_literal_citations([claim(quote)], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert audited.valid_citations == []
    assert len(audited.fabricated_citations) == 1


def test_quote_shorter_than_fifteen_original_characters_is_rejected() -> None:
    # 14 raw characters is below the A5 threshold even though it is a literal
    # substring of the chunk. The model-level minimum is bypassed on purpose to
    # exercise the deterministic gate directly.
    quote = "Retention peri"
    assert len(quote) == 14
    short_ref = CitationRef.model_construct(chunk_id=CHUNK_ID, verbatim_quote=quote)
    bypassed = AttributedClaim.model_construct(
        claim_id="c1",
        statement="Retention is 365 days.",
        citations=[short_ref],
    )
    [audited] = verify_literal_citations([bypassed], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert audited.valid_citations == []
    assert len(audited.fabricated_citations) == 1


def test_single_character_padded_to_raw_fifteen_is_rejected_after_normalization() -> None:
    # R1: padding a one-character quote up to the raw minimum no longer passes.
    # The normalized form must also reach the >=15 threshold.
    quote = "a" + " " * 14
    assert len(quote) == 15
    assert normalize_whitespace(quote) == "a"
    [audited] = verify_literal_citations([claim(quote)], POOL)
    assert audited.status is ClaimStatus.REJECTED_UNGROUNDED
    assert audited.valid_citations == []
    assert len(audited.fabricated_citations) == 1


def test_quote_with_raw_and_normalized_lengths_at_least_fifteen_still_passes() -> None:
    # Substring of the chunk with BOTH lengths >= 15 stays PENDING_VOTING.
    quote = "Retention   perio"
    assert len(quote) == 17
    assert len(normalize_whitespace(quote)) == 15
    [audited] = verify_literal_citations([claim(quote)], POOL)
    assert audited.status is ClaimStatus.PENDING_VOTING
    assert len(audited.valid_citations) == 1


def test_long_quote_with_normalized_whitespace_and_ample_length_passes() -> None:
    quote = "Retention\n\nperiod   is 365 days"
    assert len(quote) >= 15
    assert len(normalize_whitespace(quote)) >= 15
    [audited] = verify_literal_citations([claim(quote)], POOL)
    assert audited.status is ClaimStatus.PENDING_VOTING
    assert len(audited.valid_citations) == 1
