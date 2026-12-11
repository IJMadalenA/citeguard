"""Deterministic literal citation gate for the pure core."""

from uuid import UUID

from citeguard.core.contracts import (
    AttributedClaim,
    AuditedClaim,
    CitationRef,
    ClaimStatus,
    RetrievedChunk,
)

MIN_QUOTE_LENGTH = 15


def normalize_whitespace(text: str) -> str:
    """Collapse any run of whitespace into a single space and trim the ends."""
    return " ".join(text.split())


def verify_literal_citations(
    claims: list[AttributedClaim],
    pool_by_id: dict[UUID, RetrievedChunk],
) -> list[AuditedClaim]:
    """Keep citations that are long enough and literal substrings of their chunk."""
    audited: list[AuditedClaim] = []
    for claim in claims:
        valid: list[CitationRef] = []
        fabricated: list[CitationRef] = []
        for citation in claim.citations:
            chunk = pool_by_id.get(citation.chunk_id)
            quote = normalize_whitespace(citation.verbatim_quote)
            if (
                chunk is not None
                and len(citation.verbatim_quote) >= MIN_QUOTE_LENGTH
                and len(quote) >= MIN_QUOTE_LENGTH
                and quote in normalize_whitespace(chunk.content)
            ):
                valid.append(citation)
            else:
                fabricated.append(citation)
        status = ClaimStatus.PENDING_VOTING if valid else ClaimStatus.REJECTED_UNGROUNDED
        audited.append(
            AuditedClaim(
                claim_id=claim.claim_id,
                statement=claim.statement,
                status=status,
                valid_citations=valid,
                fabricated_citations=fabricated,
            )
        )
    return audited
