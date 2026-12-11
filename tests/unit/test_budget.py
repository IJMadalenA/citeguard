"""Deterministic budget tracker tests (no clock, no network)."""

import math

import pytest

from citeguard.core.budget import BudgetExceededError, BudgetTracker


def test_initial_state() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    assert budget.used_tokens == 0
    assert budget.used_cost_usd == pytest.approx(0.0)
    assert budget.remaining_tokens == 100
    assert budget.remaining_cost_usd == pytest.approx(0.10)


def test_record_usage_accumulates() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    budget.record_usage(prompt_tokens=40, completion_tokens=10, cost_usd=0.02)
    budget.record_usage(prompt_tokens=20, completion_tokens=5, cost_usd=0.01)
    assert budget.used_tokens == 75
    assert budget.used_cost_usd == pytest.approx(0.03)
    assert budget.remaining_tokens == 25
    assert budget.remaining_cost_usd == pytest.approx(0.07)


def test_check_does_not_mutate_and_allows_exact_limit() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    budget.record_usage(prompt_tokens=5, completion_tokens=0, cost_usd=0.05)
    budget.check(additional_tokens=95, additional_cost_usd=0.05)
    assert budget.used_tokens == 5
    assert budget.used_cost_usd == pytest.approx(0.05)


def test_check_rejects_excess_tokens() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=1.0)
    budget.record_usage(prompt_tokens=5, completion_tokens=0, cost_usd=0.0)
    with pytest.raises(BudgetExceededError):
        budget.check(additional_tokens=96)
    assert budget.used_tokens == 5


def test_check_rejects_excess_cost() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    with pytest.raises(BudgetExceededError):
        budget.check(additional_cost_usd=0.11)
    assert budget.used_cost_usd == pytest.approx(0.0)


def test_record_rejects_excess_tokens_without_mutation() -> None:
    budget = BudgetTracker(max_tokens=10, max_cost_usd=1.0)
    with pytest.raises(BudgetExceededError):
        budget.record_usage(prompt_tokens=6, completion_tokens=5, cost_usd=0.0)
    assert budget.used_tokens == 0
    assert budget.used_cost_usd == pytest.approx(0.0)


def test_record_rejects_excess_cost_without_mutation() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    with pytest.raises(BudgetExceededError):
        budget.record_usage(prompt_tokens=1, completion_tokens=0, cost_usd=0.11)
    assert budget.used_tokens == 0
    assert budget.used_cost_usd == pytest.approx(0.0)


def test_record_allows_exact_limits_and_blocks_further_usage() -> None:
    budget = BudgetTracker(max_tokens=10, max_cost_usd=0.50)
    budget.record_usage(prompt_tokens=4, completion_tokens=6, cost_usd=0.50)
    assert budget.used_tokens == 10
    assert budget.used_cost_usd == pytest.approx(0.50)
    assert budget.remaining_tokens == 0
    assert budget.remaining_cost_usd == pytest.approx(0.0)
    budget.check()
    with pytest.raises(BudgetExceededError):
        budget.record_usage(prompt_tokens=1, completion_tokens=0, cost_usd=0.0)
    with pytest.raises(BudgetExceededError):
        budget.record_usage(prompt_tokens=0, completion_tokens=0, cost_usd=0.01)
    assert budget.used_tokens == 10
    assert budget.used_cost_usd == pytest.approx(0.50)


@pytest.mark.parametrize(
    ("max_tokens", "max_cost_usd"),
    [
        (-1, 1.0),
        (10, math.nan),
        (10, math.inf),
        (10, -1.0),
    ],
)
def test_constructor_rejects_invalid_limits(max_tokens: int, max_cost_usd: float) -> None:
    with pytest.raises(ValueError):
        BudgetTracker(max_tokens=max_tokens, max_cost_usd=max_cost_usd)


def test_zero_limits_are_allowed() -> None:
    budget = BudgetTracker(max_tokens=0, max_cost_usd=0.0)
    budget.check()
    assert budget.remaining_tokens == 0
    assert budget.remaining_cost_usd == pytest.approx(0.0)


@pytest.mark.parametrize(
    ("prompt_tokens", "completion_tokens", "cost_usd"),
    [
        (-1, 0, 0.0),
        (0, -1, 0.0),
        (0, 0, math.nan),
        (0, 0, math.inf),
        (0, 0, -1.0),
    ],
)
def test_record_usage_rejects_invalid_values_without_mutation(
    prompt_tokens: int,
    completion_tokens: int,
    cost_usd: float,
) -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=1.0)
    with pytest.raises(ValueError):
        budget.record_usage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost_usd,
        )
    assert budget.used_tokens == 0
    assert budget.used_cost_usd == pytest.approx(0.0)


@pytest.mark.parametrize(
    ("additional_tokens", "additional_cost_usd"),
    [
        (-1, 0.0),
        (0, math.nan),
        (0, math.inf),
        (0, -1.0),
    ],
)
def test_check_rejects_invalid_values_without_mutation(
    additional_tokens: int,
    additional_cost_usd: float,
) -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=1.0)
    with pytest.raises(ValueError):
        budget.check(
            additional_tokens=additional_tokens,
            additional_cost_usd=additional_cost_usd,
        )
    assert budget.used_tokens == 0
    assert budget.used_cost_usd == pytest.approx(0.0)


def test_constructor_rejects_bool_max_tokens() -> None:
    with pytest.raises(ValueError):
        BudgetTracker(max_tokens=True, max_cost_usd=1.0)  # type: ignore[arg-type]


def test_constructor_rejects_bool_max_cost_usd() -> None:
    with pytest.raises(ValueError):
        BudgetTracker(max_tokens=10, max_cost_usd=True)


@pytest.mark.parametrize(
    ("prompt_tokens", "completion_tokens", "cost_usd"),
    [
        (True, 0, 0.0),
        (0, False, 0.0),
        (0, 0, False),
        (0, 0, True),
    ],
)
def test_record_usage_rejects_bool_values_without_mutation(
    prompt_tokens: int,
    completion_tokens: int,
    cost_usd: float,
) -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=1.0)
    with pytest.raises(ValueError):
        budget.record_usage(
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_usd=cost_usd,
        )
    assert budget.used_tokens == 0
    assert budget.used_cost_usd == pytest.approx(0.0)


@pytest.mark.parametrize(
    ("additional_tokens", "additional_cost_usd"),
    [
        (True, 0.0),
        (False, 0.0),
        (0, True),
        (0, False),
    ],
)
def test_check_rejects_bool_values_without_mutation(
    additional_tokens: int,
    additional_cost_usd: float,
) -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=1.0)
    with pytest.raises(ValueError):
        budget.check(
            additional_tokens=additional_tokens,
            additional_cost_usd=additional_cost_usd,
        )
    assert budget.used_tokens == 0
    assert budget.used_cost_usd == pytest.approx(0.0)


def test_budget_exceeded_error_message_is_exact() -> None:
    budget = BudgetTracker(max_tokens=10, max_cost_usd=1.0)
    with pytest.raises(BudgetExceededError) as exc_info:
        budget.check(additional_tokens=11)
    assert str(exc_info.value) == (
        "budget exceeded: projected 11 tokens / $0.000000, limits 10 tokens / $1.000000"
    )


def test_cost_equal_to_limit_is_allowed() -> None:
    budget = BudgetTracker(max_tokens=10, max_cost_usd=0.25)
    budget.record_usage(prompt_tokens=1, completion_tokens=0, cost_usd=0.25)
    assert budget.used_tokens == 1
    assert budget.used_cost_usd == pytest.approx(0.25)
    assert budget.remaining_tokens == 9
    assert budget.remaining_cost_usd == pytest.approx(0.0)
