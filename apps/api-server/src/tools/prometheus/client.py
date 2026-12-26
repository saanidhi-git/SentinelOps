"""Range queries against the Prometheus HTTP API."""

import math
from dataclasses import dataclass
from datetime import datetime

import httpx

from tools.http import JsonReader
from tools.registry import ToolError


@dataclass(frozen=True)
class Series:
    labels: dict[str, str]
    values: list[float]


class PrometheusClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._reader = JsonReader(client, "Prometheus")

    async def query_range(
        self, query: str, start: datetime, end: datetime, step_seconds: int
    ) -> list[Series]:
        body = await self._reader.get(
            "/api/v1/query_range",
            {
                "query": query,
                "start": start.timestamp(),
                "end": end.timestamp(),
                "step": step_seconds,
            },
        )
        try:
            return [
                Series(labels=item["metric"], values=_finite(item["values"]))
                for item in body["data"]["result"]
            ]
        except (KeyError, TypeError, ValueError) as exc:
            raise ToolError("Prometheus returned an unexpected answer") from exc


def _finite(points: list) -> list[float]:
    """Drop NaN and infinity, which Prometheus returns when it divides by zero."""
    numbers = [float(value) for _, value in points]
    return [number for number in numbers if math.isfinite(number)]
