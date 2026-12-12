"""Scripted evaluation provider tests (Phase 5, Task 9)."""

import copy
import json
import socket
from uuid import UUID

import pytest
from citeguard.evals.scripted import ScriptedLLMProvider, ScriptedProviderError

from citeguard.core.contracts import (
    CitationRef,
    CoverageLevel,
    DocumentStatus,
    DraftSynthesis,
    QueryPlan,
    RetrievalGrade,
    VerifierBallot,
    VoteVerdict,
)
from citeguard.core.prompts import build_verifier_messages
from citeguard.infra.protocols import LLMMessage, LLMResult

CHUNK_ID = UUID("11111111-1111-4111-8111-111111111111")
QUOTE = "La retención es de 365 días."
STATEMENT = "La retención es de 365 días."
MODEL = "scripted-model"

PLANNER_MESSAGES: list[LLMMessage] = [
    {"role": "user", "content": "¿Cuál es la retención de POL-001?"}
]
GRADER_MESSAGES: list[LLMMessage] = [{"role": "user", "content": "grade the retrieved pool"}]
SYNTHESIZER_MESSAGES: list[LLMMessage] = [{"role": "user", "content": "synthesize the answer"}]
VERIFIER_MESSAGES: list[LLMMessage] = build_verifier_messages(
    "strict_entailment", "c1", STATEMENT, QUOTE
)

SCRIPT: dict[str, object] = {
    "subqueries": [
        {
            "subquery_id": "s1",
            "semantic_query": "retention policy",
            "lexical_keywords": ["POL-001"],
            "filters": {
                "doc_status": "active",
                "category": None,
                "doc_ids": [],
            },
        }
    ],
    "rationale": "single lookup for retention",
    "grades": [
        {
            "coverage": "sufficient",
            "relevant_quotes": [{"doc_id": "POL-001", "quote": QUOTE}],
            "follow_doc_ids": [],
        }
    ],
    "claims": [
        {
            "claim_id": "c1",
            "statement": STATEMENT,
            "quotes": [{"doc_id": "POL-001", "quote": QUOTE}],
        }
    ],
    "ballots": {"default": "supported"},
}


class RecordingResolver:
    """Local resolver that records quote lookups and returns a fixed chunk id."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    async def __call__(self, doc_id: str, quote: str) -> UUID:
        self.calls.append((doc_id, quote))
        return CHUNK_ID


def _provider() -> tuple[ScriptedLLMProvider, RecordingResolver]:
    resolver = RecordingResolver()
    return ScriptedLLMProvider(copy.deepcopy(SCRIPT), resolver), resolver


async def _plan(provider: ScriptedLLMProvider) -> QueryPlan:
    result = await provider.complete_structured(MODEL, PLANNER_MESSAGES, QueryPlan)
    assert isinstance(result, LLMResult)
    assert isinstance(result.value, QueryPlan)
    return result.value


async def _grade(provider: ScriptedLLMProvider) -> RetrievalGrade:
    result = await provider.complete_structured(MODEL, GRADER_MESSAGES, RetrievalGrade)
    assert isinstance(result, LLMResult)
    assert isinstance(result.value, RetrievalGrade)
    return result.value


async def _draft(provider: ScriptedLLMProvider) -> DraftSynthesis:
    result = await provider.complete_structured(MODEL, SYNTHESIZER_MESSAGES, DraftSynthesis)
    assert isinstance(result, LLMResult)
    assert isinstance(result.value, DraftSynthesis)
    return result.value


async def _ballot(provider: ScriptedLLMProvider) -> VerifierBallot:
    result = await provider.complete_structured(MODEL, VERIFIER_MESSAGES, VerifierBallot)
    assert isinstance(result, LLMResult)
    assert isinstance(result.value, VerifierBallot)
    return result.value


async def _payload_dumps(provider: ScriptedLLMProvider) -> list[dict[str, object]]:
    plan = await _plan(provider)
    grade = await _grade(provider)
    draft = await _draft(provider)
    ballot = await _ballot(provider)
    return [
        plan.model_dump(mode="json"),
        grade.model_dump(mode="json"),
        draft.model_dump(mode="json"),
        ballot.model_dump(mode="json"),
    ]


async def test_complete_structured_returns_scripted_query_plan() -> None:
    provider, _ = _provider()

    plan = await _plan(provider)

    assert len(plan.subqueries) == 1
    subquery = plan.subqueries[0]
    assert subquery.subquery_id == "s1"
    assert subquery.semantic_query == "retention policy"
    assert subquery.lexical_keywords == ["POL-001"]
    assert subquery.filters.doc_status is DocumentStatus.ACTIVE
    assert subquery.filters.category is None
    assert subquery.filters.doc_ids == []
    assert plan.rationale == "single lookup for retention"


async def test_retrieval_grade_resolves_quotes_to_chunk_ids() -> None:
    provider, resolver = _provider()

    grade = await _grade(provider)

    assert grade.coverage is CoverageLevel.SUFFICIENT
    assert grade.relevant_chunk_ids == [CHUNK_ID]
    assert grade.follow_doc_ids == []
    assert resolver.calls == [("POL-001", QUOTE)]


async def test_draft_synthesis_builds_citations_from_quotes() -> None:
    provider, resolver = _provider()

    draft = await _draft(provider)

    [claim] = draft.claims
    assert claim.claim_id == "c1"
    assert claim.statement == STATEMENT
    assert claim.citations == [CitationRef(chunk_id=CHUNK_ID, verbatim_quote=QUOTE)]
    assert resolver.calls == [("POL-001", QUOTE)]


async def test_verifier_ballot_reads_role_and_claim_payload() -> None:
    assert "strict_entailment" in VERIFIER_MESSAGES[0]["content"]
    assert json.loads(VERIFIER_MESSAGES[1]["content"]) == {
        "claim_id": "c1",
        "statement": STATEMENT,
        "evidence": QUOTE,
    }
    provider, _ = _provider()

    ballot = await _ballot(provider)

    [vote] = ballot.votes
    assert vote.claim_id == "c1"
    assert vote.verdict is VoteVerdict.SUPPORTED


async def test_same_script_and_resolver_produce_identical_payloads() -> None:
    first, _ = _provider()
    second, _ = _provider()

    assert await _payload_dumps(first) == await _payload_dumps(second)


async def test_missing_quote_raises_scripted_provider_error() -> None:
    async def missing_quote(doc_id: str, quote: str) -> UUID:
        raise KeyError(f"{doc_id}: {quote}")

    provider = ScriptedLLMProvider(copy.deepcopy(SCRIPT), missing_quote)

    with pytest.raises(ScriptedProviderError):
        await _grade(provider)


async def test_provider_uses_local_resolver_without_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail_on_network(*args: object, **kwargs: object) -> None:
        raise AssertionError(f"unexpected network access: {args} {kwargs}")

    monkeypatch.setattr(socket, "create_connection", fail_on_network)
    provider, resolver = _provider()

    payloads = await _payload_dumps(provider)

    assert len(payloads) == 4
    assert resolver.calls
