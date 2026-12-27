import pytest
from core.resilience.circuit_breaker import CircuitState
from core.resilience.operating_mode import OperatingMode, mode_for

UP, DOWN, TESTING = CircuitState.CLOSED, CircuitState.OPEN, CircuitState.HALF_OPEN


@pytest.mark.parametrize(
    ("states", "mode"),
    [
        ([UP, DOWN], OperatingMode.NORMAL),
        ([DOWN, UP], OperatingMode.DEGRADED),
        ([TESTING, UP], OperatingMode.DEGRADED),
        ([DOWN, DOWN], OperatingMode.SAFE),
        ([TESTING], OperatingMode.SAFE),
        ([], OperatingMode.SAFE),
    ],
)
def test_mode_follows_provider_states(states, mode):
    assert mode_for(states) is mode


def test_only_normal_mode_allows_automated_actions():
    assert [m for m in OperatingMode if m.allows_automated_actions] == [OperatingMode.NORMAL]
