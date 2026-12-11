"""Pure prompt-builder tests (no LLM calls)."""

import pytest

from citeguard.core.contracts import SubQuery
from citeguard.core.prompts import (
    build_grader_messages,
    build_planner_messages,
    build_synthesizer_messages,
    build_verifier_messages,
)

VERIFIER_ROLES = (
    "strict_entailment",
    "numeric_scope_auditor",
    "adversarial_skeptic",
)


def assert_message_shape(messages: list[dict[str, str]]) -> None:
    assert isinstance(messages, list)
    assert messages
    assert all(isinstance(message, dict) for message in messages)
    assert all(set(message) == {"role", "content"} for message in messages)
    assert all(isinstance(message["role"], str) for message in messages)
    assert all(isinstance(message["content"], str) for message in messages)
    assert messages[0]["role"] == "system"
    assert messages[-1]["role"] == "user"


def test_planner_messages_include_question() -> None:
    question = "¿Qué retención aplica a POL-001?"
    messages = build_planner_messages(question)
    assert_message_shape(messages)
    assert question in messages[-1]["content"]


def test_grader_messages_include_subquery_and_chunks() -> None:
    subquery = SubQuery(subquery_id="s1", semantic_query="retention policy")
    messages = build_grader_messages(subquery, "chunk text")
    assert_message_shape(messages)
    assert "retention policy" in messages[-1]["content"]
    assert "chunk text" in messages[-1]["content"]


def test_synthesizer_messages_include_question_evidence_and_citation_requirement() -> None:
    messages = build_synthesizer_messages("question", "chunk text")
    assert_message_shape(messages)
    combined = " ".join(message["content"].lower() for message in messages)
    assert "question" in messages[-1]["content"]
    assert "chunk text" in messages[-1]["content"]
    assert "chunk_id" in combined
    assert "verbatim_quote" in combined


def test_verifier_profiles_are_distinct_and_specific() -> None:
    systems = {
        role: build_verifier_messages(role, "claim", "evidence")[0]["content"]
        for role in VERIFIER_ROLES
    }
    assert len(set(systems.values())) == 3

    strict = systems["strict_entailment"].lower()
    numeric = systems["numeric_scope_auditor"].lower()
    adversarial = systems["adversarial_skeptic"].lower()
    assert "entailment" in strict or "implicaci" in strict
    assert "cifra" in numeric or "numeric" in numeric or "alcance" in numeric
    assert "adversarial" in adversarial or "esceptic" in adversarial or "escéptic" in adversarial


def test_verifier_messages_include_claim_and_evidence() -> None:
    for role in VERIFIER_ROLES:
        messages = build_verifier_messages(role, "claim text", "evidence text")
        assert_message_shape(messages)
        assert "claim text" in messages[-1]["content"]
        assert "evidence text" in messages[-1]["content"]


def test_invalid_verifier_role_raises_value_error() -> None:
    with pytest.raises(ValueError):
        build_verifier_messages("unknown_profile", "claim", "evidence")
