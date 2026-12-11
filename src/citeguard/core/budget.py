"""Deterministic token and cost budget tracking for the pure core."""

import math

_COST_EPSILON = 1e-9


class BudgetExceededError(Exception):
    """Raised when projected usage would exceed the configured budget."""


def _validate_tokens(tokens: int) -> None:
    if isinstance(tokens, bool) or not isinstance(tokens, int) or tokens < 0:
        raise ValueError("tokens must be a non-negative integer")


def _validate_cost(cost_usd: float) -> None:
    if (
        isinstance(cost_usd, bool)
        or not isinstance(cost_usd, (int, float))
        or not math.isfinite(cost_usd)
        or cost_usd < 0
    ):
        raise ValueError("cost_usd must be a finite non-negative number")


class BudgetTracker:
    """Track usage against fixed token and cost limits without mutating on rejection."""

    def __init__(self, max_tokens: int, max_cost_usd: float) -> None:
        _validate_tokens(max_tokens)
        _validate_cost(max_cost_usd)
        self._max_tokens = max_tokens
        self._max_cost_usd = max_cost_usd
        self._used_tokens = 0
        self._used_cost_usd = 0.0
        self._reserved_tokens = 0
        self._reserved_cost_usd = 0.0

    @property
    def used_tokens(self) -> int:
        return self._used_tokens

    @property
    def used_cost_usd(self) -> float:
        return self._used_cost_usd

    @property
    def reserved_tokens(self) -> int:
        return self._reserved_tokens

    @property
    def reserved_cost_usd(self) -> float:
        return self._reserved_cost_usd

    @property
    def remaining_tokens(self) -> int:
        return self._max_tokens - self._used_tokens - self._reserved_tokens

    @property
    def remaining_cost_usd(self) -> float:
        return self._max_cost_usd - self._used_cost_usd - self._reserved_cost_usd

    def _raise_if_exceeded(self, projected_tokens: int, projected_cost: float) -> None:
        if (
            projected_tokens > self._max_tokens
            or projected_cost > self._max_cost_usd + _COST_EPSILON
        ):
            raise BudgetExceededError(
                "budget exceeded: "
                f"projected {projected_tokens} tokens / ${projected_cost:.6f}, "
                f"limits {self._max_tokens} tokens / ${self._max_cost_usd:.6f}"
            )

    def check(self, additional_tokens: int = 0, additional_cost_usd: float = 0.0) -> None:
        """Raise if usage plus reservations plus the addition would exceed either limit."""
        _validate_tokens(additional_tokens)
        _validate_cost(additional_cost_usd)
        self._raise_if_exceeded(
            self._used_tokens + self._reserved_tokens + additional_tokens,
            self._used_cost_usd + self._reserved_cost_usd + additional_cost_usd,
        )

    def reserve(self, tokens: int, cost: float) -> None:
        """Reserve budget for an in-flight call without mutating on rejection."""
        _validate_tokens(tokens)
        _validate_cost(cost)
        self.check(additional_tokens=tokens, additional_cost_usd=cost)
        self._reserved_tokens += tokens
        self._reserved_cost_usd += cost

    def settle(
        self,
        reserved_tokens: int,
        reserved_cost: float,
        actual_tokens: int,
        actual_cost: float,
    ) -> None:
        """Release one reservation and record the call's actual usage."""
        _validate_tokens(reserved_tokens)
        _validate_cost(reserved_cost)
        _validate_tokens(actual_tokens)
        _validate_cost(actual_cost)
        if (
            reserved_tokens > self._reserved_tokens
            or reserved_cost > self._reserved_cost_usd + _COST_EPSILON
        ):
            raise ValueError("settled reservation exceeds the outstanding reservation")
        self._raise_if_exceeded(
            self._used_tokens + actual_tokens,
            self._used_cost_usd + actual_cost,
        )
        self._reserved_tokens -= reserved_tokens
        self._reserved_cost_usd -= reserved_cost
        self._used_tokens += actual_tokens
        self._used_cost_usd += actual_cost

    def record_usage(self, prompt_tokens: int, completion_tokens: int, cost_usd: float) -> None:
        """Record a completed LLM call after validating the projected totals."""
        _validate_tokens(prompt_tokens)
        _validate_tokens(completion_tokens)
        _validate_cost(cost_usd)
        tokens = prompt_tokens + completion_tokens
        self.check(additional_tokens=tokens, additional_cost_usd=cost_usd)
        self._used_tokens += tokens
        self._used_cost_usd += cost_usd
