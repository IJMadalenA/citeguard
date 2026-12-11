"""Per-million-token pricing for OpenAI-compatible models."""

from __future__ import annotations

_TOKENS_PER_MILLION = 1_000_000

# (prompt USD, completion USD) per 1M tokens.
_PRICING: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "text-embedding-3-small": (0.02, 0.0),
}


class PricingError(Exception):
    """Raised when a model has no configured token pricing."""


def _validate_tokens(tokens: int) -> None:
    if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
        raise ValueError("tokens must be a non-negative integer")


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """Return the USD cost for the given token counts."""
    _validate_tokens(prompt_tokens)
    _validate_tokens(completion_tokens)
    try:
        prompt_price, completion_price = _PRICING[model]
    except KeyError:
        raise PricingError(f"unknown model pricing: {model}") from None
    return (
        prompt_tokens * prompt_price + completion_tokens * completion_price
    ) / _TOKENS_PER_MILLION
