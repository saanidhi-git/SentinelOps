"""Decide whether a metric is unusual. The numbers are starting points, not universal truths."""

from typing import Any

from tools.prometheus.tools import Metric

from agents._base.report import Evidence

_HIGH_ERROR_RATE = 0.05
_RISE_LIMITS = {
    Metric.ERROR_RATE: 2.0,
    Metric.LATENCY_P95: 1.5,
    Metric.REQUEST_RATE: 2.0,
    Metric.CPU: 1.5,
    Metric.MEMORY: 1.3,
}
_LABELS = {
    Metric.ERROR_RATE: "Error rate",
    Metric.LATENCY_P95: "95th percentile latency",
    Metric.REQUEST_RATE: "Request rate",
    Metric.CPU: "CPU use",
    Metric.MEMORY: "Memory use",
}


def find_anomaly(metric: Metric, data: dict[str, Any]) -> Evidence | None:
    """`data` is the result of the get_service_metric tool and must contain data."""
    average, before, ratio = data["average"], data["average_before"], data["change_ratio"]
    label = _LABELS[metric]

    if metric is Metric.ERROR_RATE and average >= _HIGH_ERROR_RATE:
        text = f"{label} averaged {average:.1%}"
        text += f", compared with {before:.1%} before." if before is not None else "."
        return _evidence(metric, text, 0.6 + average, data)
    if ratio is None:
        return None
    if ratio >= _RISE_LIMITS[metric]:
        # Going from almost no errors to very few is a big ratio but not a problem.
        if metric is Metric.ERROR_RATE and average < 0.01:
            return None
        return _evidence(metric, f"{label} rose to {ratio:.1f} times its level before.",
                         0.3 + ratio / 10, data)
    if metric is Metric.REQUEST_RATE and ratio <= 0.5:
        return _evidence(metric, f"{label} fell by {1 - ratio:.0%}.", 0.4 + (1 - ratio) / 2, data)
    return None


def _evidence(metric: Metric, summary: str, strength: float, data: dict[str, Any]) -> Evidence:
    return Evidence(
        id=f"metrics:{metric}", summary=summary, strength=round(min(strength, 0.95), 2), data=data
    )
