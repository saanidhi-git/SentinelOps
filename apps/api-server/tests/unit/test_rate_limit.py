import pytest
from core.exceptions import RateLimitError
from core.rate_limit import RateLimiter


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_limit_applies_per_key_and_recovers():
    clock = Clock()
    limiter = RateLimiter(limit=2, window=60, clock=clock)
    limiter.check("a")
    clock.now = 10
    limiter.check("a")
    with pytest.raises(RateLimitError) as error:
        limiter.check("a")
    assert error.value.headers == {"Retry-After": "50"}
    limiter.check("b")

    clock.now = 60
    limiter.check("a")
    with pytest.raises(RateLimitError):
        limiter.check("a")


def test_idle_clients_are_forgotten():
    clock = Clock()
    limiter = RateLimiter(limit=5, window=60, clock=clock)
    for number in range(100):
        limiter.check(str(number))
    clock.now = 61
    limiter.check("new")
    assert set(limiter._hits) == {"new"}
