"""Deterministic voting consensus and final research status for the pure core."""

from citeguard.core.contracts import (
    AuditedClaim,
    ClaimStatus,
    ClaimVote,
    ResearchStatus,
    VerifierBallot,
    VoteVerdict,
)


def resolve_voting_consensus(
    claims: list[AuditedClaim],
    ballots_by_role: dict[str, VerifierBallot],
    min_support: int = 2,
) -> list[AuditedClaim]:
    """Resolve pending claims; a single CONTRADICTED vote vetoes the claim."""
    if min_support < 1:
        raise ValueError("min_support must be at least 1")
    resolved: list[AuditedClaim] = []
    for claim in claims:
        if claim.status is not ClaimStatus.PENDING_VOTING:
            resolved.append(claim)
            continue
        votes: list[tuple[str, ClaimVote]] = []
        for role, ballot in ballots_by_role.items():
            seen: set[str] = set()
            for vote in ballot.votes:
                if vote.claim_id in seen:
                    continue
                seen.add(vote.claim_id)
                if vote.claim_id == claim.claim_id:
                    votes.append((role, vote))
        supported = sum(1 for _, vote in votes if vote.verdict is VoteVerdict.SUPPORTED)
        contradicted = sum(1 for _, vote in votes if vote.verdict is VoteVerdict.CONTRADICTED)
        status = (
            ClaimStatus.VERIFIED
            if supported >= min_support and contradicted == 0
            else ClaimStatus.REJECTED_BY_VOTING
        )
        resolved.append(claim.model_copy(update={"status": status, "votes": votes}))
    return resolved


def resolve_research_status(
    verified_claims: list[AuditedClaim],
    rejected_claims: list[AuditedClaim],
    unanswered_aspects: list[str],
) -> ResearchStatus:
    """Derive the final research status from verified, rejected, and unanswered parts."""
    if not verified_claims:
        return ResearchStatus.INSUFFICIENT_EVIDENCE
    if rejected_claims or unanswered_aspects:
        return ResearchStatus.PARTIAL_ANSWER
    return ResearchStatus.ANSWERED
