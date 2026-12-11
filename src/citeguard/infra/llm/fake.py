"""Deterministic fake LLM and embedding providers for tests."""

import asyncio
import hashlib
import math
import re
from collections import defaultdict, deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import cast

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


class FakeLLMProvider:
    """Programmable structured-output provider with per-schema latency."""

    def __init__(self, latency_by_schema: Mapping[str, float] | None = None) -> None:
        self._latency_by_schema = dict(latency_by_schema or {})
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
        if not queue:
            raise RuntimeError(f"no programmed response for schema {schema_name}")
        programmed = queue.popleft()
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
