"""Sliding-window rate limiter.

Counts live in this process's memory, so each API process has its own limit.
"""

import math
import time
from collections import deque
from collections.abc import Callable

from core.exceptions import RateLimitError


class RateLimiter:
    def __init__(
        self, limit: int, window: float = 60, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._limit = limit
        self._window = window
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._next_cleanup = clock() + window

    def check(self, key: str) -> None:
        """Count one request for this key, or raise if it is over the limit."""
        now = self._clock()
        if now >= self._next_cleanup:
            self._forget_idle_keys(now)
        hits = self._hits.setdefault(key, deque())
        while hits and hits[0] <= now - self._window:
            hits.popleft()
        if len(hits) >= self._limit:
            raise RateLimitError(retry_after=math.ceil(hits[0] + self._window - now))
        hits.append(now)

    def _forget_idle_keys(self, now: float) -> None:
        cutoff = now - self._window
        self._hits = {key: hits for key, hits in self._hits.items() if hits[-1] > cutoff}
        self._next_cleanup = now + self._window
