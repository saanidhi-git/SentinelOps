"""Stop calling a failing service for a while, then test it with one call."""

import time
from collections.abc import Callable
from enum import StrEnum


class CircuitState(StrEnum):
    CLOSED = "closed"  # working normally
    OPEN = "open"  # failing, calls are skipped
    HALF_OPEN = "half_open"  # ready for one test call


class CircuitBreaker:
    def __init__(
        self,
        failure_limit: int = 3,
        recovery_seconds: float = 30,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._failure_limit = failure_limit
        self._recovery_seconds = recovery_seconds
        self._clock = clock
        self._failures = 0
        self._opened_at: float | None = None
        self._testing = False

    @property
    def state(self) -> CircuitState:
        if self._opened_at is None:
            return CircuitState.CLOSED
        if self._clock() - self._opened_at >= self._recovery_seconds:
            return CircuitState.HALF_OPEN
        return CircuitState.OPEN

    def try_acquire(self) -> bool:
        """Ask to make a call. After True, report how it went with one of the methods below."""
        state = self.state
        if state is CircuitState.CLOSED:
            return True
        if state is CircuitState.OPEN or self._testing:
            return False
        self._testing = True
        return True

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None
        self._testing = False

    def record_failure(self) -> None:
        self._failures += 1
        if self._testing or self._failures >= self._failure_limit:
            self._opened_at = self._clock()
        self._testing = False

    def release(self) -> None:
        """The call was cancelled, so it says nothing about the service."""
        self._testing = False
