"""Deterministic budget tracker tests (no clock, no network)."""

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
