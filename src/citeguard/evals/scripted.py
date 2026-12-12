"""Scripted LLM provider replaying evaluation-case scripts without network access."""

import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from typing import Any, cast
from uuid import UUID

from citeguard.core.contracts import (
    AttributedClaim,
    CitationRef,
    ClaimVote,
    CoverageLevel,
    DraftSynthesis,
    QueryPlan,
    RetrievalGrade,
    SubQuery,
    VerifierBallot,
    VoteVerdict,
)
from citeguard.infra.protocols import LLMMessage, LLMResult

type QuoteResolver = Callable[[str, str], Awaitable[UUID]]

_VERIFIER_ROLES = ("strict_entailment", "numeric_scope_auditor", "adversarial_skeptic")


class ScriptedProviderError(RuntimeError):
    """Raised when a scripted request cannot be satisfied."""


def _last_user_content(messages: Sequence[LLMMessage]) -> str:
    for message in reversed(messages):
        if message.get("role") == "user":
            return message.get("content", "")
    return ""


class ScriptedLLMProvider:
    """Deterministic provider that replays a scripted evaluation case."""

    def __init__(self, script: Mapping[str, Any], resolver: QuoteResolver) -> None:
        self._script = script
        self._resolver = resolver
        self._grade_index = 0

    async def _resolve(self, doc_id: str, quote: str) -> UUID:
        try:
            return await self._resolver(doc_id, quote)
        except ScriptedProviderError:
            raise
        except Exception as exc:
            raise ScriptedProviderError(f"unresolved quote: {doc_id}: {quote}") from exc

    async def _query_plan(self) -> QueryPlan:
        subqueries = [
            SubQuery.model_validate(item) for item in cast("list[Any]", self._script["subqueries"])
        ]
        return QueryPlan(subqueries=subqueries, rationale=str(self._script["rationale"]))

    async def _retrieval_grade(self) -> RetrievalGrade:
        grades = cast("list[Mapping[str, Any]]", self._script.get("grades", []))
        if self._grade_index >= len(grades):
            return RetrievalGrade(coverage=CoverageLevel.INSUFFICIENT)
        grade = grades[self._grade_index]
        self._grade_index += 1
        relevant_quotes = cast("list[Mapping[str, str]]", grade.get("relevant_quotes", []))
        return RetrievalGrade(
            relevant_chunk_ids=[
                await self._resolve(item["doc_id"], item["quote"]) for item in relevant_quotes
            ],
            coverage=CoverageLevel(str(grade["coverage"])),
            missing_information=str(grade.get("missing_information", "")),
            follow_doc_ids=list(cast("list[str]", grade.get("follow_doc_ids", []))),
        )

    async def _draft_synthesis(self) -> DraftSynthesis:
        claims: list[AttributedClaim] = []
        for raw in cast("list[Mapping[str, Any]]", self._script.get("claims", [])):
            quotes = cast("list[Mapping[str, str]]", raw.get("quotes", []))
            claims.append(
                AttributedClaim(
                    claim_id=str(raw["claim_id"]),
                    statement=str(raw["statement"]),
                    citations=[
                        CitationRef(
                            chunk_id=await self._resolve(item["doc_id"], item["quote"]),
                            verbatim_quote=item["quote"],
                        )
                        for item in quotes
                    ],
                )
            )
        return DraftSynthesis(claims=claims)

    async def _verifier_ballot(self, messages: Sequence[LLMMessage]) -> VerifierBallot:
        system = "\n".join(
            message.get("content", "") for message in messages if message.get("role") == "system"
        )
        role = next((name for name in _VERIFIER_ROLES if name in system), None)
        if role is None:
            raise ScriptedProviderError("verifier role not found in system prompt")
        claim_id = str(json.loads(_last_user_content(messages))["claim_id"])
        ballots = cast("Mapping[str, str]", self._script.get("ballots", {}))
        verdict = ballots.get(role, ballots.get("default"))
        if verdict is None:
            raise ScriptedProviderError(f"no scripted verdict for role {role}")
        return VerifierBallot(
            votes=[
                ClaimVote(
                    claim_id=claim_id,
                    verdict=VoteVerdict(verdict),
                    reason="scripted",
                )
            ]
        )

    async def complete_structured[T](
        self,
        model: str,
        messages: Sequence[LLMMessage],
        schema: type[T],
    ) -> LLMResult[T]:
        if schema is QueryPlan:
            value: object = await self._query_plan()
        elif schema is RetrievalGrade:
            value = await self._retrieval_grade()
        elif schema is DraftSynthesis:
            value = await self._draft_synthesis()
        elif schema is VerifierBallot:
            value = await self._verifier_ballot(messages)
        else:
            raise ScriptedProviderError(f"no scripted response for schema {schema.__name__}")
        return LLMResult(
            value=cast("T", value),
            prompt_tokens=max(1, sum(len(message.get("content", "")) for message in messages)),
            completion_tokens=max(1, len(repr(value)) // 4),
            latency_ms=0.0,
            cost_usd=0.0,
            model=model,
        )
