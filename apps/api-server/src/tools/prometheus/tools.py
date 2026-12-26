"""Service health metrics, compared with the period just before.

Agents pick a metric by name and never write PromQL, so they cannot run arbitrary queries.
"""

from datetime import UTC, datetime, timedelta
from enum import StrEnum
from statistics import fmean
from typing import Any

from pydantic import Field

from tools.prometheus.client import PrometheusClient
from tools.registry import ServiceName, Tool, ToolArguments


class Metric(StrEnum):
    REQUEST_RATE = "request_rate"
    ERROR_RATE = "error_rate"
    LATENCY_P95 = "latency_p95"
    CPU = "cpu"
    MEMORY = "memory"


# $S is replaced with the service name.
_QUERIES: dict[Metric, tuple[str, str]] = {
    Metric.REQUEST_RATE: (
        'sum(rate(http_requests_total{service="$S"}[2m]))',
        "requests per second",
    ),
    Metric.ERROR_RATE: (
        '(sum(rate(http_requests_total{service="$S",status=~"5.."}[2m])) or vector(0))'
        ' / sum(rate(http_requests_total{service="$S"}[2m]))',
        "share of requests that failed, 0 to 1",
    ),
    Metric.LATENCY_P95: (
        "histogram_quantile(0.95, sum by (le) "
        '(rate(http_request_duration_seconds_bucket{service="$S"}[2m])))',
        "seconds",
    ),
    Metric.CPU: ('sum(rate(process_cpu_seconds_total{service="$S"}[2m]))', "CPU cores"),
    Metric.MEMORY: ('sum(process_resident_memory_bytes{service="$S"})', "bytes"),
}


class ServiceMetricArguments(ToolArguments):
    service: ServiceName
    metric: Metric
    minutes: int = Field(default=30, ge=5, le=360, description="How far back to look")


def summarize(before: list[float], current: list[float]) -> dict[str, Any]:
    summary: dict[str, Any] = {"has_data": bool(current)}
    if not current:
        return summary
    average = fmean(current)
    summary |= {
        "latest": current[-1],
        "average": average,
        "minimum": min(current),
        "maximum": max(current),
        "average_before": None,
        "change_ratio": None,
    }
    if before:
        summary["average_before"] = fmean(before)
        if summary["average_before"]:
            summary["change_ratio"] = average / summary["average_before"]
    return summary


def prometheus_tools(client: PrometheusClient) -> list[Tool]:
    async def service_metric(args: ServiceMetricArguments) -> dict[str, Any]:
        template, unit = _QUERIES[args.metric]
        query = template.replace("$S", args.service)
        window = timedelta(minutes=args.minutes)
        now = datetime.now(UTC)
        step = max(15, args.minutes * 60 // 120)

        async def values(end: datetime) -> list[float]:
            series = await client.query_range(query, end - window, end, step)
            return series[0].values if series else []

        current, before = await values(now), await values(now - window)
        return {
            "service": args.service,
            "metric": args.metric.value,
            "unit": unit,
            "minutes": args.minutes,
            **summarize(before, current),
        }

    return [
        Tool(
            name="get_service_metric",
            description=(
                "Get one health metric for a service over recent minutes, "
                "compared with the same length of time just before."
            ),
            arguments=ServiceMetricArguments,
            run=service_metric,
        )
    ]
