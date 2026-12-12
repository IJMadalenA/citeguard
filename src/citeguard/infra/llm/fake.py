"""Deterministic fake LLM and embedding providers for tests."""

import asyncio
import hashlib
import json
import math
import re
from collections import defaultdict, deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import cast
from uuid import UUID

from citeguard.core.contracts import (
    AttributedClaim,
    CitationRef,
    ClaimVote,
    CoverageLevel,
    DraftSynthesis,
    QueryPlan,
    RetrievalGrade,
    SearchFilters,
    SubQuery,
    VerifierBallot,
    VoteVerdict,
)
from citeguard.infra.protocols import LLMMessage, LLMResult

_WORD = re.compile(r"\w+", re.UNICODE)


def _features(text: str) -> list[str]:
    words = _WORD.findall(text.casefold())
    compact = " ".join(words)
    features = [f"w:{word}" for word in words]
    features.extend(f"b:{first} {second}" for first, second in pairwise(words))
    features.extend(f"c:{compact[index : index + 3]}" for index in range(len(compact) - 2))
    return features or [f"t:{compact}"]


def _vector(text: str, dimensions: int) -> list[float]:
    vector = [0.0] * dimensions
    for feature in _features(text):
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=16).digest()
        bucket = int.from_bytes(digest[1:], "big") % dimensions
        vector[bucket] += 1.0 if digest[0] & 1 else -1.0
    norm = math.sqrt(math.fsum(value * value for value in vector))
    if norm == 0.0:
        vector[0] = 1.0
        return vector
    return [value / norm for value in vector]


class FakeEmbeddingProvider:
    """Feature-hashing embeddings: deterministic, signed, and L2-normalized."""

    def __init__(self, dimensions: int) -> None:
        if dimensions <= 0:
            raise ValueError("dimensions must be positive")
        self.dimensions = dimensions

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [_vector(text, self.dimensions) for text in texts]


@dataclass(frozen=True, slots=True)
class LLMCall:
    """Recorded invocation of the fake provider."""

    model: str
    messages: Sequence[LLMMessage]
    schema_name: str


def _last_user_content(messages: Sequence[LLMMessage]) -> str:
    for message in reversed(messages):
        if message.get("role") == "user":
            return message.get("content", "")
    return ""


def _auto_query_plan(messages: Sequence[LLMMessage]) -> QueryPlan:
    question = " ".join(_last_user_content(messages).split())
    question = question.removeprefix("Pregunta:").strip()
    if len(question) < 5:
        question = "consulta general"
    return QueryPlan(
        subqueries=[
            SubQuery(
                subquery_id="s1",
                semantic_query=question[:400],
                filters=SearchFilters(),
            )
        ],
        rationale="Auto-generated plan for deterministic offline runs.",
    )


def _auto_retrieval_grade(messages: Sequence[LLMMessage]) -> RetrievalGrade:
    try:
        payload = json.loads(_last_user_content(messages))
        chunk_ids = [UUID(str(chunk["chunk_id"])) for chunk in payload.get("chunks", [])]
    except (AttributeError, KeyError, TypeError, ValueError):
        chunk_ids = []
    return RetrievalGrade(
        relevant_chunk_ids=chunk_ids,
        coverage=CoverageLevel.SUFFICIENT if chunk_ids else CoverageLevel.INSUFFICIENT,
    )


_CHUNK_BLOCK = re.compile(
    r"chunk_id:\s*(\S+).*?\ncontent:\n(.*?)(?:\n\n---\n\n|\n<<<EVIDENCE_END>>>|\Z)",
    re.DOTALL,
)


def _auto_draft_synthesis(messages: Sequence[LLMMessage]) -> DraftSynthesis:
    match = _CHUNK_BLOCK.search(_last_user_content(messages))
    if match is None:
        return DraftSynthesis()
    quote = " ".join(match.group(2).split())
    if len(quote) < 15:
        return DraftSynthesis()
    first_sentence = re.split(r"(?<=[.!?])\s+", quote, maxsplit=1)[0]
    statement = first_sentence[:400].lstrip("- ").replace("**", "").strip()
    if len(statement) < 10:
        statement = quote[:400]
    citation_quote = quote[:220]
    if len(quote) > len(citation_quote) and " " in citation_quote:
        citation_quote = citation_quote.rsplit(" ", 1)[0]
    return DraftSynthesis(
        claims=[
            AttributedClaim(
                claim_id="c1",
                statement=statement,
                citations=[
                    CitationRef(chunk_id=UUID(match.group(1)), verbatim_quote=citation_quote),
                ],
            )
        ]
    )


def _auto_ballot(messages: Sequence[LLMMessage]) -> VerifierBallot:
    try:
        claim_id = str(json.loads(_last_user_content(messages))["claim_id"])
    except (KeyError, TypeError, ValueError):
        return VerifierBallot(votes=[])
    return VerifierBallot(
        votes=[
            ClaimVote(
                claim_id=claim_id,
                verdict=VoteVerdict.SUPPORTED,
                reason="Fake provider auto-support.",
            )
        ]
    )


def _auto_value(schema: type[object], messages: Sequence[LLMMessage]) -> object:
    if schema is QueryPlan:
        return _auto_query_plan(messages)
    if schema is RetrievalGrade:
        return _auto_retrieval_grade(messages)
    if schema is DraftSynthesis:
        return _auto_draft_synthesis(messages)
    if schema is VerifierBallot:
        return _auto_ballot(messages)
    raise RuntimeError(f"no auto response for schema {schema.__name__}")


class FakeLLMProvider:
    """Programmable structured-output provider with per-schema latency."""

    def __init__(
        self,
        latency_by_schema: Mapping[str, float] | None = None,
        *,
        auto: bool = False,
    ) -> None:
        self._latency_by_schema = dict(latency_by_schema or {})
        self._auto = auto
        self._queues: dict[str, deque[object]] = defaultdict(deque)
        self.calls: list[LLMCall] = []

    def enqueue(self, schema_name: str, value: object) -> None:
        self._queues[schema_name].append(value)

    def enqueue_error(self, schema_name: str, error: BaseException) -> None:
        self._queues[schema_name].append(error)

    async def complete_structured[T](
        self,
        model: str,
        messages: Sequence[LLMMessage],
        schema: type[T],
    ) -> LLMResult[T]:
        schema_name = schema.__name__
        latency_s = self._latency_by_schema.get(schema_name, 0.0)
        self.calls.append(LLMCall(model=model, messages=list(messages), schema_name=schema_name))
        await asyncio.sleep(latency_s)

        queue = self._queues[schema_name]
        if queue:
            programmed = queue.popleft()
        elif self._auto:
            programmed = _auto_value(schema, messages)
        else:
            raise RuntimeError(f"no programmed response for schema {schema_name}")
        if isinstance(programmed, BaseException):
            raise programmed

        return LLMResult(
            value=cast("T", programmed),
            prompt_tokens=max(1, sum(len(message.get("content", "")) for message in messages)),
            completion_tokens=max(1, len(repr(programmed)) // 4),
            latency_ms=latency_s * 1000.0,
            cost_usd=0.0,
            model=model,
        )
