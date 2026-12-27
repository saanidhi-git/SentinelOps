import pytest
from core.resilience.circuit_breaker import CircuitBreaker, CircuitState


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def open_breaker(clock):
    breaker = CircuitBreaker(failure_limit=2, recovery_seconds=30, clock=clock)
    breaker.record_failure()
    assert breaker.state is CircuitState.CLOSED
    breaker.record_failure()
    return breaker


def test_opens_after_repeated_failures(open_breaker):
    assert open_breaker.state is CircuitState.OPEN
    assert not open_breaker.try_acquire()


def test_success_resets_the_count(clock):
    breaker = CircuitBreaker(failure_limit=2, clock=clock)
    breaker.record_failure()
    breaker.record_success()
    breaker.record_failure()
    assert breaker.state is CircuitState.CLOSED


def test_only_one_test_call_then_closes(open_breaker, clock):
    clock.now = 30
    assert open_breaker.try_acquire()
    assert not open_breaker.try_acquire()
    open_breaker.record_success()
    assert open_breaker.state is CircuitState.CLOSED


def test_failed_test_call_waits_again(open_breaker, clock):
    clock.now = 30
    assert open_breaker.try_acquire()
    open_breaker.record_failure()
    assert not open_breaker.try_acquire()
    clock.now = 60
    assert open_breaker.try_acquire()


def test_cancelled_test_call_can_be_repeated(open_breaker, clock):
    clock.now = 30
    assert open_breaker.try_acquire()
    open_breaker.release()
    assert open_breaker.try_acquire()
