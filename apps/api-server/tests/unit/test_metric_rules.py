import pytest
from agents.metrics_agent.rules import find_anomaly
from tools.prometheus.tools import Metric


def data(average, before):
    ratio = average / before if before else None
    return {"average": average, "average_before": before, "change_ratio": ratio}


@pytest.mark.parametrize(
    ("metric", "average", "before", "text"),
    [
        (Metric.ERROR_RATE, 0.2, 0.01, "averaged 20.0%, compared with 1.0% before"),
        (Metric.ERROR_RATE, 0.2, None, "averaged 20.0%."),
        (Metric.ERROR_RATE, 0.2, 0, "averaged 20.0%, compared with 0.0% before"),
        (Metric.ERROR_RATE, 0.03, 0.01, "rose to 3.0 times"),
        (Metric.LATENCY_P95, 2, 1, "rose to 2.0 times"),
        (Metric.REQUEST_RATE, 0, 100, "fell by 100%"),
        (Metric.MEMORY, 1.4e9, 1e9, "rose to 1.4 times"),
    ],
)
def test_unusual_values_become_evidence(metric, average, before, text):
    evidence = find_anomaly(metric, data(average, before))
    assert text in evidence.summary
    assert evidence.id == f"metrics:{metric.value}"
    assert 0 < evidence.strength <= 0.95


@pytest.mark.parametrize(
    ("metric", "average", "before"),
    [
        (Metric.ERROR_RATE, 0.002, 0.0001),
        (Metric.LATENCY_P95, 1.1, 1),
        (Metric.CPU, 0.2, 1),
        (Metric.MEMORY, 1e9, None),
    ],
)
def test_normal_values_do_not(metric, average, before):
    assert find_anomaly(metric, data(average, before)) is None


def test_bigger_change_is_stronger_evidence():
    small, big = [find_anomaly(Metric.CPU, data(x, 1)).strength for x in (2, 5)]
    assert small < big
