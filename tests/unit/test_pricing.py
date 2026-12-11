"""Pricing table tests for the OpenAI-compatible LLM adapter (Phase 3, Task 7)."""

import pytest
from citeguard.infra.llm.pricing import PricingError, estimate_cost

MILLION = 1_000_000


def test_gpt_4o_mini_prompt_and_completion_price() -> None:
    assert estimate_cost("gpt-4o-mini", MILLION, MILLION) == pytest.approx(0.75)


def test_gpt_4o_prompt_and_completion_price() -> None:
    assert estimate_cost("gpt-4o", MILLION, MILLION) == pytest.approx(12.50)


def test_embedding_model_charges_prompt_tokens_only() -> None:
    assert estimate_cost("text-embedding-3-small", MILLION, 0) == pytest.approx(0.02)


def test_cost_scales_linearly_with_tokens() -> None:
    assert estimate_cost("gpt-4o-mini", 500_000, 250_000) == pytest.approx(0.225)


def test_zero_tokens_cost_nothing() -> None:
    assert estimate_cost("gpt-4o-mini", 0, 0) == 0.0


def test_unknown_model_raises_pricing_error() -> None:
    with pytest.raises(PricingError):
        estimate_cost("unknown-model", 1, 1)
