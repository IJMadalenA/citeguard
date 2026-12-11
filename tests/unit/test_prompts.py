"""Pure prompt-builder tests (no LLM calls)."""

import json
import re
from typing import Any
from uuid import UUID

import pytest

from citeguard.core.contracts import DocumentStatus, RetrievedChunk, SubQuery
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

RETRIEVAL_GRADE_KEYS = (
    "relevant_chunk_ids",
    "coverage",
    "missing_information",
    "refined_semantic_query",
    "refined_lexical_keywords",
    "follow_doc_ids",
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


def retrieved_chunk(
    chunk_id: str,
    doc_id: str = "RFC-001",
    section_path: str = "RFC-001 > Scope",
    content: str = "Content",
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=UUID(chunk_id),
        doc_id=doc_id,
        title="Title",
        version="1.0",
        status=DocumentStatus.ACTIVE,
        section_path=section_path,
        content=content,
        rrf_score=0.0,
    )


def chunk_entries(value: Any) -> list[dict[str, Any]]:
    """Find every chunk-shaped mapping anywhere in a decoded JSON payload."""
    if isinstance(value, dict):
        if "chunk_id" in value and "content" in value:
            return [value]
        return [entry for nested in value.values() for entry in chunk_entries(nested)]
    if isinstance(value, list):
        return [entry for nested in value for entry in chunk_entries(nested)]
    return []


def test_planner_messages_include_question() -> None:
    question = "¿Qué retención aplica a POL-001?"
    messages = build_planner_messages(question)
    assert_message_shape(messages)
    assert question in messages[-1]["content"]


def test_planner_system_requests_query_plan_json_schema() -> None:
    system = build_planner_messages("question")[0]["content"].lower()
    assert "json" in system
    for key in (
        "subqueries",
        "rationale",
        "subquery_id",
        "semantic_query",
        "lexical_keywords",
        "filters",
    ):
        assert key in system


def test_grader_messages_include_subquery_and_full_chunk_pool() -> None:
    subquery = SubQuery(subquery_id="s1", semantic_query="retention policy")
    chunks = [
        retrieved_chunk(
            "00000000-0000-0000-0000-000000000001",
            doc_id="POL-001",
            section_path="POL-001 > Retention",
            content="Retention period is 365 days.",
        ),
        retrieved_chunk(
            "00000000-0000-0000-0000-000000000002",
            doc_id="RFC-004",
            section_path="RFC-004 > Keys",
            content="Rotación de claves cada 90 días.",
        ),
    ]

    messages = build_grader_messages(subquery, chunks)
    assert_message_shape(messages)
    user = messages[-1]["content"]
    payload = json.loads(user)
    entries = chunk_entries(payload)

    assert len(entries) == len(chunks)
    by_id = {entry["chunk_id"]: entry for entry in entries}
    assert set(by_id) == {str(chunk.chunk_id) for chunk in chunks}
    for chunk in chunks:
        entry = by_id[str(chunk.chunk_id)]
        assert entry["doc_id"] == chunk.doc_id
        assert entry["section_path"] == chunk.section_path
        assert entry["content"] == chunk.content
    assert subquery.subquery_id in user
    assert subquery.semantic_query in user


def test_grader_system_requests_retrieval_grade_json_schema() -> None:
    subquery = SubQuery(subquery_id="s1", semantic_query="retention policy")
    system = build_grader_messages(subquery, [])[0]["content"].lower()
    assert "json" in system
    for key in RETRIEVAL_GRADE_KEYS:
        assert key in system


def test_synthesizer_messages_include_question_evidence_and_citation_requirement() -> None:
    messages = build_synthesizer_messages("question", "chunk text")
    assert_message_shape(messages)
    combined = " ".join(message["content"].lower() for message in messages)
    assert "question" in messages[-1]["content"]
    assert "chunk text" in messages[-1]["content"]
    assert "chunk_id" in combined
    assert "verbatim_quote" in combined


def test_synthesizer_system_requests_draft_json_schema_and_verbatim_markdown_copying() -> None:
    system = build_synthesizer_messages("question", "chunk text")[0]["content"]
    lowered = system.lower()
    assert "json" in lowered
    for key in (
        "claims",
        "claim_id",
        "statement",
        "citations",
        "chunk_id",
        "verbatim_quote",
        "unanswered_aspects",
    ):
        assert key in lowered
    assert "markdown" in lowered
    assert "**" in system
    assert "`" in system
    assert any(
        marker in lowered
        for marker in ("exactamente", "literal", "sin normalizar", "sin normalización")
    )


def test_verifier_profiles_are_distinct_and_specific() -> None:
    systems = {
        role: build_verifier_messages(role, "c1", "claim", "evidence")[0]["content"]
        for role in VERIFIER_ROLES
    }
    assert len(set(systems.values())) == 3

    strict = systems["strict_entailment"].lower()
    numeric = systems["numeric_scope_auditor"].lower()
    adversarial = systems["adversarial_skeptic"].lower()
    assert "entailment" in strict or "implicaci" in strict
    assert "cifra" in numeric or "numeric" in numeric or "alcance" in numeric
    assert "adversarial" in adversarial or "esceptic" in adversarial or "escéptic" in adversarial


def test_verifier_system_requests_ballot_json_schema() -> None:
    for role in VERIFIER_ROLES:
        system = build_verifier_messages(role, "c1", "claim", "evidence")[0]["content"].lower()
        assert "json" in system
        for key in ("votes", "claim_id", "verdict", "reason"):
            assert key in system


def test_verifier_messages_include_claim_fields_and_evidence() -> None:
    for role in VERIFIER_ROLES:
        messages = build_verifier_messages(role, "c1", "claim text", "evidence text")
        assert_message_shape(messages)
        payload = json.loads(messages[-1]["content"])
        assert payload["claim_id"] == "c1"
        assert payload["statement"] == "claim text"
        assert payload["evidence"] == "evidence text"


def test_invalid_verifier_role_raises_value_error() -> None:
    with pytest.raises(ValueError):
        build_verifier_messages("unknown_profile", "c1", "claim", "evidence")


def assert_literal_enum_array(system: str, values: tuple[str, ...]) -> None:
    """The inline JSON schema must show the enum as a literal array of strings."""
    pattern = r"\[\s*" + r"\s*,\s*".join(re.escape(f'"{value}"') for value in values) + r"\s*\]"
    assert re.search(pattern, system), f"expected literal JSON enum array {values} in {system!r}"


def test_verifier_schema_uses_literal_supported_unsupported_contradicted_array() -> None:
    # R6: enums in inline JSON schemas are literal arrays, never pipe notation.
    system = build_verifier_messages("strict_entailment", "c1", "claim", "evidence")[0]["content"]
    assert "supported|unsupported|contradicted" not in system
    assert_literal_enum_array(system, ("supported", "unsupported", "contradicted"))


def test_grader_schema_uses_literal_sufficient_partial_insufficient_array() -> None:
    # R6: coverage enum is a literal JSON array, never pipe notation.
    subquery = SubQuery(subquery_id="s1", semantic_query="retention policy")
    system = build_grader_messages(subquery, [])[0]["content"]
    assert "sufficient|partial|insufficient" not in system
    assert_literal_enum_array(system, ("sufficient", "partial", "insufficient"))


def test_planner_system_defaults_doc_status_to_active_and_requests_exact_tokens() -> None:
    # R2: queries target active documents by default; historical/derogated
    # versions only when the question explicitly asks for them.
    system = build_planner_messages("question")[0]["content"]
    lowered = system.lower()
    assert '"doc_status": "active"' in system
    assert '"doc_status": null' not in system
    assert "null" in lowered
    assert any(
        marker in lowered
        for marker in (
            "historial",
            "histórico",
            "historico",
            "deprecad",
            "derogad",
            "obsolet",
            "versiones anteriores",
        )
    )
    assert any(marker in lowered for marker in ("por defecto", "solo", "únicamente", "unicamente"))
    # R2: lexical keywords must capture exact codes, figures and identifiers.
    assert "lexical_keywords" in lowered
    assert any(marker in lowered for marker in ("código", "codigo", "códigos", "codigos"))
    assert any(
        marker in lowered
        for marker in ("cifra", "cifras", "número", "numero", "numéric", "numeric")
    )
    assert any(marker in lowered for marker in ("identificador", "identificadores"))
    assert any(marker in lowered for marker in ("exact", "literal"))
