"""A stand-in for Prometheus, Loki and GitHub that serves made-up incidents.

It answers in the real formats, so the real tools read from it. Problems always started some
minutes before now, whenever that is.
"""

import re
import time
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import FastAPI, HTTPException
from tools.prometheus.tools import QUERIES, Metric

from simulation.scenario import Scenario

_NORMAL = {
    Metric.REQUEST_RATE: 100.0,
    Metric.ERROR_RATE: 0.002,
    Metric.LATENCY_P95: 0.2,
    Metric.CPU: 0.5,
    Metric.MEMORY: 400e6,
}
_EVERYDAY_LINE = "INFO request handled"
_MATCHES = re.compile(r'\|~ "((?:[^"\\]|\\.)*)"')


def create_monitoring(scenarios: list[Scenario]) -> FastAPI:
    app = FastAPI(title="Simulated monitoring")
    by_service = {scenario.service: scenario for scenario in scenarios}

    def find(query: str, source: str) -> Scenario | None:
        match = re.search(r'service="([^"]+)"', query)
        scenario = by_service.get(match.group(1)) if match else None
        if scenario and source in scenario.unavailable:
            raise HTTPException(500, "Simulated outage")
        return scenario

    def repository(service: str) -> Scenario:
        if service not in by_service:
            raise HTTPException(404)
        return find(f'service="{service}"', "github")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/query_range")
    async def prometheus(query: str, start: float, end: float, step: float) -> dict[str, Any]:
        scenario = find(query, "prometheus")
        if scenario is None:
            return {"status": "success", "data": {"resultType": "matrix", "result": []}}
        metric = _metric_of(query, scenario.service)
        normal, unusual = scenario.metrics.get(metric, (_NORMAL[metric], _NORMAL[metric]))
        began = time.time() - scenario.started * 60
        points = [start + step * i for i in range(int((end - start) / step) + 1)]
        values = [[at, str(unusual if at >= began else normal)] for at in points]
        result = [{"metric": {}, "values": values}]
        return {"status": "success", "data": {"resultType": "matrix", "result": result}}

    @app.get("/loki/api/v1/query_range")
    async def loki(query: str, start: datetime, end: datetime, limit: int) -> dict[str, Any]:
        scenario = find(query, "loki")
        lines = _lines(scenario) if scenario else []
        for pattern in _MATCHES.findall(query):
            lines = [line for line in lines if re.search(pattern, line[1])]
        lines = [line for line in lines if start <= line[0] <= end]
        lines.sort(key=lambda line: line[0], reverse=True)
        values = [[str(int(at.timestamp() * 1e9)), text] for at, text in lines[:limit]]
        result = [{"stream": {}, "values": values}] if values else []
        return {"status": "success", "data": {"resultType": "streams", "result": result}}

    @app.get("/repos/{owner}/{service}/deployments")
    async def deployments(owner: str, service: str) -> list[dict[str, Any]]:
        now = datetime.now(UTC)
        found = [
            {
                "id": number,
                "sha": item.sha,
                "environment": "production",
                "created_at": (now - timedelta(minutes=item.at)).isoformat(),
            }
            for number, item in enumerate(repository(service).deployments)
        ]
        return sorted(found, key=lambda item: item["created_at"], reverse=True)

    @app.get("/repos/{owner}/{service}/deployments/{number}/statuses")
    async def statuses(owner: str, service: str, number: int) -> list[dict[str, str]]:
        return [{"state": repository(service).deployments[number].state}]

    @app.get("/repos/{owner}/{service}/commits/{sha}")
    async def commit(owner: str, service: str, sha: str) -> dict[str, Any]:
        for item in repository(service).deployments:
            if item.sha.startswith(sha):
                files = [{"filename": f, "additions": 9, "deletions": 3} for f in item.files]
                return {"sha": item.sha, "commit": {"message": item.message}, "files": files}
        raise HTTPException(404)

    return app


def _metric_of(query: str, service: str) -> Metric:
    for metric, (template, _) in QUERIES.items():
        if template.replace("$S", service) == query:
            return metric
    raise HTTPException(400, "Only the queries of the Prometheus tool are supported")


def _lines(scenario: Scenario) -> list[tuple[datetime, str]]:
    """Each event is spread evenly from its start until now."""
    now = datetime.now(UTC)
    lines = [(now - timedelta(minutes=minute), _EVERYDAY_LINE) for minute in range(30)]
    for event in scenario.logs:
        gap = timedelta(minutes=event.since) / event.count
        lines += [(now - gap * number, event.text) for number in range(1, event.count + 1)]
    return lines
