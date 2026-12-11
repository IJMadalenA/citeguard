"""Mutation sentinels for the pure core contracts.

These tests pin observable behaviour that surviving mutants tended to weaken:
exact defaults, exact text composition, deterministic ordering, and error
messages. They are deterministic, local, and do not touch the network or a DB.
"""

import inspect
import json
from itertools import pairwise
from uuid import UUID

import pytest

from citeguard.core.budget import BudgetExceededError, BudgetTracker
from citeguard.core.chunker import chunk_markdown
from citeguard.core.contracts import (
    AuditedClaim,
    ClaimStatus,
    ClaimVote,
    DocumentStatus,
    RetrievedChunk,
    SubQuery,
    VerifierBallot,
    VoteVerdict,
)
from citeguard.core.cross_refs import extract_cross_references
from citeguard.core.prompts import (
    build_grader_messages,
    build_planner_messages,
    build_synthesizer_messages,
    build_verifier_messages,
)
from citeguard.core.rrf import consolidate_evidence_pool, reciprocal_rank_fusion
from citeguard.core.voting_rules import resolve_voting_consensus

A = UUID("00000000-0000-0000-0000-00000000000a")
B = UUID("00000000-0000-0000-0000-00000000000b")
C = UUID("00000000-0000-0000-0000-00000000000c")


def chunk(chunk_id: UUID, content: str = "content", score: float = 0.0) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        doc_id="RFC-001",
        title="Title",
        version="1.0",
        status=DocumentStatus.ACTIVE,
        section_path="RFC-001 > Scope",
        content=content,
        rrf_score=score,
    )


def audit(claim_id: str = "c1") -> AuditedClaim:
    return AuditedClaim(
        claim_id=claim_id,
        statement="A sufficiently long statement.",
        status=ClaimStatus.PENDING_VOTING,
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


def nested_mappings(value: object) -> list[dict[str, object]]:
    if isinstance(value, dict):
        return [value, *(item for nested in value.values() for item in nested_mappings(nested))]
    if isinstance(value, list):
        return [item for nested in value for item in nested_mappings(nested)]
    return []


def suffix_prefix_overlap(left: str, right: str, limit: int | None = None) -> int:
    maximum = min(len(left), len(right)) if limit is None else min(limit, len(left), len(right))
    for size in range(maximum, 0, -1):
        if left.endswith(right[:size]):
            return size
    return 0


def test_public_function_signatures_and_defaults() -> None:
    chunk_sig = inspect.signature(chunk_markdown)
    assert list(chunk_sig.parameters) == [
        "text",
        "doc_id",
        "target_chars",
        "overlap_chars",
        "max_block_chars",
    ]
    assert chunk_sig.parameters["target_chars"].default == 1100
    assert chunk_sig.parameters["overlap_chars"].default == 150
    assert chunk_sig.parameters["max_block_chars"].default == 8000

    fusion_sig = inspect.signature(reciprocal_rank_fusion)
    assert list(fusion_sig.parameters) == ["dense_hits", "lexical_hits", "k", "top_k"]
    assert fusion_sig.parameters["k"].default == 60
    assert fusion_sig.parameters["top_k"].default == 6

    consolidation_sig = inspect.signature(consolidate_evidence_pool)
    assert list(consolidation_sig.parameters) == ["per_subquery_chunks", "max_chars"]
    assert consolidation_sig.parameters["max_chars"].default == 24000


def test_chunker_simple_paragraph_content_is_exact() -> None:
    chunks = chunk_markdown("A simple paragraph.", "RFC-001")
    assert len(chunks) == 1
    assert chunks[0].section_path == "RFC-001"
    assert chunks[0].content == "A simple paragraph."


def test_chunker_table_content_is_exact() -> None:
    table = "| key | value |\n| --- | --- |\n| alpha | 1 |\n| beta | 2 |"
    chunks = chunk_markdown(table, "RFC-001")
    assert len(chunks) == 1
    assert chunks[0].content == table


def test_chunker_fence_content_is_exact() -> None:
    fence = "```python\nprint('x')\n```"
    chunks = chunk_markdown(fence, "RFC-001")
    assert len(chunks) == 1
    assert chunks[0].content == fence


def test_chunker_indented_fence_content_is_exact() -> None:
    fence = "  ```python\n  print('x')\n  ```"
    chunks = chunk_markdown(fence, "RFC-001")
    assert len(chunks) == 1
    assert chunks[0].content == fence


def test_chunker_section_path_is_doc_id_without_headings() -> None:
    chunks = chunk_markdown("Plain body.", "RFC-001")
    assert chunks
    assert all(item.section_path == "RFC-001" for item in chunks)


def test_chunker_later_h1_resets_hierarchy() -> None:
    # H1 is the document root and resets the heading stack; it never becomes
    # part of section_path. A later H1 starts a fresh root.
    text = "## Alpha\n\nA.\n\n# RFC-001 — New root\n\nB.\n\n## Beta\n\nC.\n"
    chunks = chunk_markdown(text, "RFC-001")
    assert [item.section_path for item in chunks] == [
        "RFC-001 > Alpha",
        "RFC-001",
        "RFC-001 > Beta",
    ]


def test_chunker_overlap_zero_and_one() -> None:
    text = "\n\n".join(["A" * 60 + "0", "B" * 60 + "1", "C" * 60 + "2", "D" * 60 + "3"])

    no_overlap = chunk_markdown(text, "RFC-001", target_chars=70, overlap_chars=0)
    assert len(no_overlap) > 1
    assert all(
        suffix_prefix_overlap(left.content, right.content) == 0
        for left, right in pairwise(no_overlap)
    )

    one_overlap = chunk_markdown(text, "RFC-001", target_chars=70, overlap_chars=1)
    overlaps = [
        suffix_prefix_overlap(left.content, right.content) for left, right in pairwise(one_overlap)
    ]
    assert all(size <= 1 for size in overlaps)
    assert any(size == 1 for size in overlaps)


def test_chunker_target_exact_does_not_split_and_one_less_does() -> None:
    paragraph = "x" * 40
    text = "\n\n".join([paragraph, paragraph, paragraph])
    assert len(chunk_markdown(text, "RFC-001", target_chars=124, overlap_chars=0)) == 1
    assert len(chunk_markdown(text, "RFC-001", target_chars=123, overlap_chars=0)) == 2


def test_cross_refs_continue_after_excluded_reference() -> None:
    assert extract_cross_references("POL-001 then RFC-004", {"POL-001"}) == ["RFC-004"]


def test_cross_refs_duplicate_before_new_reference() -> None:
    assert extract_cross_references("RFC-001 RFC-001 POL-001", set()) == ["RFC-001", "POL-001"]


def test_voting_votes_preserve_role_and_verdict() -> None:
    result = resolve_voting_consensus(
        [audit()],
        {
            "strict_entailment": ballot("c1", VoteVerdict.SUPPORTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.SUPPORTED),
        },
    )
    votes = dict(result[0].votes)
    assert set(votes) == {"strict_entailment", "numeric_scope_auditor"}
    assert votes["strict_entailment"].verdict is VoteVerdict.SUPPORTED
    assert votes["numeric_scope_auditor"].verdict is VoteVerdict.SUPPORTED


def test_voting_single_contradicted_vote_prevents_verification() -> None:
    result = resolve_voting_consensus(
        [audit()],
        {
            "strict_entailment": ballot("c1", VoteVerdict.CONTRADICTED),
            "numeric_scope_auditor": ballot("c1", VoteVerdict.SUPPORTED),
            "adversarial_skeptic": ballot("c1", VoteVerdict.SUPPORTED),
        },
    )
    assert result[0].status is ClaimStatus.REJECTED_BY_VOTING
    contradicted = [vote for _, vote in result[0].votes if vote.verdict is VoteVerdict.CONTRADICTED]
    assert len(contradicted) == 1


def test_prompt_verifier_profiles_declare_ballot_schema() -> None:
    strict = build_verifier_messages("strict_entailment", "c1", "claim", "evidence")[0]["content"]
    numeric = build_verifier_messages("numeric_scope_auditor", "c1", "claim", "evidence")[0][
        "content"
    ]
    adversarial = build_verifier_messages("adversarial_skeptic", "c1", "claim", "evidence")[0][
        "content"
    ]

    assert len({strict, numeric, adversarial}) == 3
    for system in (strict, numeric, adversarial):
        lowered = system.lower()
        for key in ("votes", "claim_id", "verdict", "reason", "json"):
            assert key in lowered


def test_prompt_systems_declare_required_json_schemas() -> None:
    planner = build_planner_messages("question")[0]["content"].lower()
    grader = build_grader_messages(
        SubQuery(subquery_id="s1", semantic_query="retention policy"),
        [],
    )[0]["content"].lower()
    synthesizer = build_synthesizer_messages("question", "chunk text")[0]["content"].lower()

    assert "json" in planner
    for key in ("subqueries", "rationale", "subquery_id", "semantic_query"):
        assert key in planner

    assert "json" in grader
    for key in (
        "relevant_chunk_ids",
        "coverage",
        "missing_information",
        "refined_semantic_query",
        "refined_lexical_keywords",
        "follow_doc_ids",
    ):
        assert key in grader

    assert "json" in synthesizer
    for key in (
        "claims",
        "claim_id",
        "statement",
        "citations",
        "chunk_id",
        "verbatim_quote",
    ):
        assert key in synthesizer
    assert "markdown" in synthesizer
    assert any(
        marker in synthesizer
        for marker in ("exactamente", "literal", "sin normalizar", "sin normalización")
    )
    for system in (planner, grader, synthesizer):
        assert "no inventes datos" in system


def test_prompt_unicode_is_not_escaped_in_user_content() -> None:
    question = "¿Qué retención aplica a POL-001?"
    planner_user = build_planner_messages(question)[-1]["content"]
    assert "¿" in planner_user
    assert "\\u00bf" not in planner_user

    subquery = SubQuery(subquery_id="s1", semantic_query="¿cifras y plazos?")
    grader_user = build_grader_messages(subquery, [chunk(A, "ñandú 🚀")])[-1]["content"]
    assert "¿" in grader_user
    assert "\\u00bf" not in grader_user
    assert "ñandú" in grader_user


def test_grader_payload_contains_full_chunk_objects() -> None:
    subquery = SubQuery(subquery_id="s1", semantic_query="retention policy")
    payload = json.loads(build_grader_messages(subquery, [chunk(A, "chunk text")])[-1]["content"])
    chunk_mappings = [mapping for mapping in nested_mappings(payload) if "chunk_id" in mapping]
    assert len(chunk_mappings) == 1
    entry = chunk_mappings[0]
    assert entry["chunk_id"] == str(A)
    assert entry["doc_id"] == "RFC-001"
    assert entry["section_path"] == "RFC-001 > Scope"
    assert entry["content"] == "chunk text"


def test_invalid_verifier_role_message_is_exact() -> None:
    with pytest.raises(ValueError) as exc_info:
        build_verifier_messages("unknown_profile", "c1", "claim", "evidence")
    assert str(exc_info.value) == "unknown verifier role: unknown_profile"


def test_budget_remaining_values_are_exact() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    assert budget.remaining_tokens == 100
    assert budget.remaining_cost_usd == pytest.approx(0.10)
    budget.record_usage(prompt_tokens=30, completion_tokens=20, cost_usd=0.04)
    assert budget.used_tokens == 50
    assert budget.used_cost_usd == pytest.approx(0.04)
    assert budget.remaining_tokens == 50
    assert budget.remaining_cost_usd == pytest.approx(0.06)


def test_budget_two_records_accumulate_exactly() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    budget.record_usage(prompt_tokens=10, completion_tokens=5, cost_usd=0.01)
    budget.record_usage(prompt_tokens=20, completion_tokens=5, cost_usd=0.02)
    assert budget.used_tokens == 40
    assert budget.used_cost_usd == pytest.approx(0.03)
    assert budget.remaining_tokens == 60
    assert budget.remaining_cost_usd == pytest.approx(0.07)


def test_budget_failure_does_not_mutate_after_usage() -> None:
    budget = BudgetTracker(max_tokens=10, max_cost_usd=1.0)
    budget.record_usage(prompt_tokens=2, completion_tokens=1, cost_usd=0.10)
    with pytest.raises(BudgetExceededError):
        budget.record_usage(prompt_tokens=6, completion_tokens=5, cost_usd=0.0)
    assert budget.used_tokens == 3
    assert budget.used_cost_usd == pytest.approx(0.10)


def test_rrf_tie_order_is_chunk_id_in_both_input_orders() -> None:
    dense_first = reciprocal_rank_fusion([chunk(A)], [chunk(B)], top_k=2)
    lexical_first = reciprocal_rank_fusion([chunk(B)], [chunk(A)], top_k=2)
    assert [item.chunk_id for item in dense_first] == [A, B]
    assert [item.chunk_id for item in lexical_first] == [A, B]


def test_rrf_default_top_k_returns_six_of_seven() -> None:
    hits = [chunk(UUID(int=index + 1)) for index in range(7)]
    result = reciprocal_rank_fusion(hits, [])
    assert len(result) == 6
    assert [item.chunk_id for item in result] == [item.chunk_id for item in hits[:6]]


def test_consolidation_cap_uses_cumulative_length_across_three_chunks() -> None:
    result = consolidate_evidence_pool(
        [
            [chunk(A, "a" * 10, 0.4)],
            [chunk(B, "b" * 10, 0.3)],
            [chunk(C, "c" * 10, 0.2)],
        ],
        max_chars=25,
    )
    assert [item.chunk_id for item in result] == [A, B]
