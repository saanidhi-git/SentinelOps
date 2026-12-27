import pytest
from causality.signals import SignalKind, to_signal
from signal_helpers import deployment, log, metric, minutes_before


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("java.lang.OutOfMemoryError: Java heap space", SignalKind.OUT_OF_MEMORY),
        ("write failed: no space left on device", SignalKind.DISK_FULL),
        ("lookup db: no such host", SignalKind.NETWORK),
        ("dial tcp 10.0.0.1:5432: connection refused", SignalKind.CONNECTION),
        ("timeout waiting for connection pool", SignalKind.CONNECTION),
        ("request timed out after 5s", SignalKind.TIMEOUT),
        ("permission denied for table orders", SignalKind.ACCESS_DENIED),
        ("NullPointerException in OrderService", SignalKind.OTHER_ERROR),
        ("room not found", SignalKind.OTHER_ERROR),
    ],
)
def test_log_text_decides_the_kind(text, kind):
    found = to_signal(log(1, text, before=5))
    assert (found.kind, found.first_seen) == (kind, minutes_before(5))


def test_metrics_and_deployments():
    assert to_signal(metric("latency_p95")).kind is SignalKind.LATENCY
    assert to_signal(metric("request_rate", ratio=3)).kind is SignalKind.TRAFFIC_RISE
    assert to_signal(metric("request_rate", ratio=0.2)).kind is SignalKind.TRAFFIC_DROP
    change = to_signal(deployment(before=12))
    assert (change.kind, change.first_seen) == (SignalKind.CHANGE, minutes_before(12))
