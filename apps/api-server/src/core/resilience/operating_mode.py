"""How much of the system's reasoning is available right now."""

from collections.abc import Iterable
from enum import StrEnum

from core.resilience.circuit_breaker import CircuitState


class OperatingMode(StrEnum):
    NORMAL = "normal"  # the preferred LLM provider works
    DEGRADED = "degraded"  # only a backup provider works
    SAFE = "safe"  # no provider works, so built-in rules are used

    @property
    def allows_automated_actions(self) -> bool:
        return self is OperatingMode.NORMAL


def mode_for(states: Iterable[CircuitState]) -> OperatingMode:
    """Work out the mode from provider states, listed in order of preference."""
    # A half-open provider is not trusted until its test call succeeds.
    working = [state is CircuitState.CLOSED for state in states]
    if not any(working):
        return OperatingMode.SAFE
    return OperatingMode.NORMAL if working[0] else OperatingMode.DEGRADED
