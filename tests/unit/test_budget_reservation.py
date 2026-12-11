"""Atomic budget reservation tests (Phase 3, Task 9; no clock, no network)."""

import asyncio

import pytest

from citeguard.core.budget import BudgetExceededError, BudgetTracker


def test_initial_state_has_no_reservations() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    assert budget.reserved_tokens == 0
    assert budget.reserved_cost_usd == pytest.approx(0.0)
    assert budget.remaining_tokens == 100
    assert budget.remaining_cost_usd == pytest.approx(0.10)


def test_reserve_accumulates_reserved_and_reduces_remaining() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    budget.reserve(tokens=40, cost=0.04)
    budget.reserve(tokens=20, cost=0.02)
    assert budget.used_tokens == 0
    assert budget.used_cost_usd == pytest.approx(0.0)
    assert budget.reserved_tokens == 60
    assert budget.reserved_cost_usd == pytest.approx(0.06)
    assert budget.remaining_tokens == 40
    assert budget.remaining_cost_usd == pytest.approx(0.04)


def test_check_counts_used_plus_reserved() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    budget.record_usage(prompt_tokens=10, completion_tokens=0, cost_usd=0.01)
    budget.reserve(tokens=50, cost=0.05)
    budget.check(additional_tokens=40, additional_cost_usd=0.04)
    with pytest.raises(BudgetExceededError):
        budget.check(additional_tokens=41)
    with pytest.raises(BudgetExceededError):
        budget.check(additional_cost_usd=0.041)


def test_excess_reservation_does_not_mutate_state() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    budget.reserve(tokens=60, cost=0.06)
    with pytest.raises(BudgetExceededError):
        budget.reserve(tokens=41, cost=0.0)
    assert budget.reserved_tokens == 60
    assert budget.reserved_cost_usd == pytest.approx(0.06)
    assert budget.used_tokens == 0
    with pytest.raises(BudgetExceededError):
        budget.reserve(tokens=10, cost=0.041)
    assert budget.reserved_tokens == 60
    assert budget.reserved_cost_usd == pytest.approx(0.06)
    assert budget.used_tokens == 0


def test_settle_releases_reservation_and_records_actual_usage() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=0.10)
    budget.reserve(tokens=60, cost=0.06)
    budget.settle(
        reserved_tokens=60,
        reserved_cost=0.06,
        actual_tokens=45,
        actual_cost=0.045,
    )
    assert budget.reserved_tokens == 0
    assert budget.reserved_cost_usd == pytest.approx(0.0)
    assert budget.used_tokens == 45
    assert budget.used_cost_usd == pytest.approx(0.045)
    assert budget.remaining_tokens == 55
    assert budget.remaining_cost_usd == pytest.approx(0.055)
    budget.check(additional_tokens=55, additional_cost_usd=0.055)


def test_settle_only_releases_the_given_reservation() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=1.0)
    budget.reserve(tokens=30, cost=0.03)
    budget.reserve(tokens=20, cost=0.02)
    budget.settle(
        reserved_tokens=30,
        reserved_cost=0.03,
        actual_tokens=25,
        actual_cost=0.025,
    )
    assert budget.reserved_tokens == 20
    assert budget.reserved_cost_usd == pytest.approx(0.02)
    assert budget.used_tokens == 25
    assert budget.used_cost_usd == pytest.approx(0.025)
    assert budget.remaining_tokens == 55


async def test_concurrent_reservations_under_lock_never_exceed_limit() -> None:
    budget = BudgetTracker(max_tokens=100, max_cost_usd=1.0)
    lock = asyncio.Lock()
    outcomes: list[bool] = []

    async def attempt() -> None:
        async with lock:
            try:
                budget.reserve(tokens=60, cost=0.0)
            except BudgetExceededError:
                outcomes.append(False)
            else:
                outcomes.append(True)

    await asyncio.gather(attempt(), attempt())

    assert sorted(outcomes) == [False, True]
    assert budget.reserved_tokens == 60
    assert budget.remaining_tokens == 40
