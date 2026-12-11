"""Voting consensus and final research status tests."""

import pytest

from citeguard.core.contracts import (
    AuditedClaim,
    ClaimStatus,
    ClaimVote,
    ResearchStatus,
    VerifierBallot,
    VoteVerdict,
)
from citeguard.core.voting_rules import resolve_research_status, resolve_voting_consensus


def audit(claim_id: str, status: ClaimStatus = ClaimStatus.PENDING_VOTING) -> AuditedClaim:
    return AuditedClaim(
        claim_id=claim_id,
        statement="A sufficiently long statement.",
        status=status,
    )


def ballot(claim_id: str, verdict: VoteVerdict) -> VerifierBallot:
    return VerifierBallot(
        votes=[
            ClaimVote(
                claim_id=claim_id,
                verdict=verdict,
                reason="The evidence was reviewed.",
            )
        ]
    )


def test_two_supported_and_zero_contradicted_is_verified() -> None:
    result = resolve_voting_consensus(
        [audit("c1")],
        {
            "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.SUPPORTED),
        },
    )
    assert result[0].status is ClaimStatus.VERIFIED


def test_two_supported_one_unsupported_is_verified() -> None:
    result = resolve_voting_consensus(
        [audit("c1")],
        {
            "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.SUPPORTED),
            "adversarial_skeptic": ballot("c1", VoteVerdict.UNSUPPORTED),
        },
    )
    assert result[0].status is ClaimStatus.VERIFIED


def test_one_contradicted_vetoes_the_claim() -> None:
    result = resolve_voting_consensus(
        [audit("c1")],
        {
            "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.CONTRADICTED),
            "adversarial_skeptic": ballot("c1", VoteVerdict.SUPPORTED),
        },
    )
    assert result[0].status is ClaimStatus.REJECTED_BY_VOTING


def test_one_supported_and_two_unsupported_is_rejected() -> None:
    result = resolve_voting_consensus(
        [audit("c1")],
        {
            "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.UNSUPPORTED),
            "adversarial_skeptic": ballot("c1", VoteVerdict.UNSUPPORTED),
        },
    )
    assert result[0].status is ClaimStatus.REJECTED_BY_VOTING


def test_no_ballots_is_rejected() -> None:
    result = resolve_voting_consensus([audit("c1")], {})
    assert result[0].status is ClaimStatus.REJECTED_BY_VOTING


def test_min_support_parameter_is_respected() -> None:
    two_support = {
        "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
        "numeric_scope_auditor": ballot("c1", VoteVerdict.SUPPORTED),
        "adversarial_skeptic": ballot("c1", VoteVerdict.UNSUPPORTED),
    }
    three_support = {
        "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
        "numeric_scope_auditor": ballot("c1", VoteVerdict.SUPPORTED),
        "adversarial_skeptic": ballot("c1", VoteVerdict.SUPPORTED),
    }
    assert (
        resolve_voting_consensus([audit("c1")], two_support, min_support=3)[0].status
        is ClaimStatus.REJECTED_BY_VOTING
    )
    assert (
        resolve_voting_consensus([audit("c1")], three_support, min_support=3)[0].status
        is ClaimStatus.VERIFIED
    )


def test_already_resolved_claims_are_not_reverified() -> None:
    rejected = audit("c1", ClaimStatus.REJECTED_UNGROUNDED)
    verified = audit("c2", ClaimStatus.VERIFIED)
    result = resolve_voting_consensus(
        [rejected, verified],
        {
            "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.SUPPORTED),
            "adversarial_skeptic": ballot("c1", VoteVerdict.SUPPORTED),
        },
    )
    assert result[0].status is ClaimStatus.REJECTED_UNGROUNDED
    assert result[1].status is ClaimStatus.VERIFIED


def test_multiple_claims_are_resolved_independently() -> None:
    result = resolve_voting_consensus(
        [audit("c1"), audit("c2")],
        {
            "strict_entailment": VerifierBallot(
                votes=[
                    ClaimVote(
                        claim_id="c1",
                        verdict=VoteVerdict.SUPPORTED,
                        reason="The evidence was reviewed.",
                    ),
                    ClaimVote(
                        claim_id="c2",
                        verdict=VoteVerdict.CONTRADICTED,
                        reason="The evidence was reviewed.",
                    ),
                ]
            ),
            "numeric_scope_auditor": VerifierBallot(
                votes=[
                    ClaimVote(
                        claim_id="c1",
                        verdict=VoteVerdict.SUPPORTED,
                        reason="The evidence was reviewed.",
                    ),
                    ClaimVote(
                        claim_id="c2",
                        verdict=VoteVerdict.SUPPORTED,
                        reason="The evidence was reviewed.",
                    ),
                ]
            ),
        },
    )
    by_id = {item.claim_id: item.status for item in result}
    assert by_id["c1"] is ClaimStatus.VERIFIED
    assert by_id["c2"] is ClaimStatus.REJECTED_BY_VOTING


def test_research_status_answered() -> None:
    assert resolve_research_status([audit("c1", ClaimStatus.VERIFIED)], [], []) is (
        ResearchStatus.ANSWERED
    )


def test_research_status_partial_when_rejected_or_unanswered() -> None:
    verified = audit("c1", ClaimStatus.VERIFIED)
    rejected = audit("c2", ClaimStatus.REJECTED_BY_VOTING)
    assert resolve_research_status([verified], [rejected], []) is ResearchStatus.PARTIAL_ANSWER
    assert resolve_research_status([verified], [], ["missing backups"]) is (
        ResearchStatus.PARTIAL_ANSWER
    )
    assert resolve_research_status([verified], [rejected], ["missing backups"]) is (
        ResearchStatus.PARTIAL_ANSWER
    )


def test_research_status_insufficient_when_no_verified_claims() -> None:
    rejected = audit("c2", ClaimStatus.REJECTED_BY_VOTING)
    assert resolve_research_status([], [rejected], []) is ResearchStatus.INSUFFICIENT_EVIDENCE
    assert resolve_research_status([], [], ["missing backups"]) is (
        ResearchStatus.INSUFFICIENT_EVIDENCE
    )
    assert resolve_research_status([], [], []) is ResearchStatus.INSUFFICIENT_EVIDENCE


@pytest.mark.parametrize("min_support", [0, -1])
def test_min_support_below_one_is_rejected(min_support: int) -> None:
    with pytest.raises(ValueError):
        resolve_voting_consensus([audit("c1")], {}, min_support=min_support)


def test_duplicate_votes_within_one_ballot_count_once_per_role() -> None:
    duplicate_ballot = VerifierBallot(
        votes=[
            ClaimVote(
                claim_id="c1",
                verdict=VoteVerdict.SUPPORTED,
                reason="The evidence was reviewed.",
            ),
            ClaimVote(
                claim_id="c1",
                verdict=VoteVerdict.SUPPORTED,
                reason="The evidence was reviewed.",
            ),
        ]
    )
    result = resolve_voting_consensus(
        [audit("c1")],
        {"strict_entailment": duplicate_ballot},
        min_support=2,
    )
    assert result[0].status is ClaimStatus.REJECTED_BY_VOTING
