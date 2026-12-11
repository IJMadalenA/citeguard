"""Deterministic token and cost budget tracking for the pure core."""

_COST_EPSILON = 1e-9


class BudgetExceededError(Exception):
    """Raised when projected usage would exceed the configured budget."""


class BudgetTracker:
    """Track usage against fixed token and cost limits without mutating on rejection."""

    def __init__(self, max_tokens: int, max_cost_usd: float) -> None:
        self._max_tokens = max_tokens
        self._max_cost_usd = max_cost_usd
        self._used_tokens = 0
        self._used_cost_usd = 0.0

    @property
    def used_tokens(self) -> int:
        return self._used_tokens

    @property
    def used_cost_usd(self) -> float:
        return self._used_cost_usd

    @property
    def remaining_tokens(self) -> int:
        return self._max_tokens - self._used_tokens

    @property
    def remaining_cost_usd(self) -> float:
        return self._max_cost_usd - self._used_cost_usd

    def check(self, additional_tokens: int = 0, additional_cost_usd: float = 0.0) -> None:
        """Raise if the projected usage would exceed either limit."""
        projected_tokens = self._used_tokens + additional_tokens
        projected_cost = self._used_cost_usd + additional_cost_usd
        if (
            projected_tokens > self._max_tokens
            or projected_cost > self._max_cost_usd + _COST_EPSILON
        ):
            raise BudgetExceededError(
                "budget exceeded: "
                f"projected {projected_tokens} tokens / ${projected_cost:.6f}, "
                f"limits {self._max_tokens} tokens / ${self._max_cost_usd:.6f}"
            )

    def record_usage(self, prompt_tokens: int, completion_tokens: int, cost_usd: float) -> None:
        """Record a completed LLM call after validating the projected totals."""
        tokens = prompt_tokens + completion_tokens
        self.check(additional_tokens=tokens, additional_cost_usd=cost_usd)
        self._used_tokens += tokens
        self._used_cost_usd += cost_usd
