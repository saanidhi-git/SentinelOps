"""Numbers about the API itself, for Prometheus.

The names are the ones SentinelOps looks for in other services, so it can watch itself too.
"""

import time

from db.models import Approval, ApprovalStatus, Incident, IncidentStatus
from db.models.base import utc_now
from fastapi import FastAPI, Request, Response
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    ProcessCollector,
    generate_latest,
)
from sqlalchemy import func, select


def add_metrics(app: FastAPI) -> None:
    # One registry per app, because tests create many apps in one process.
    registry = CollectorRegistry()
    ProcessCollector(registry=registry)
    requests = Counter(
        "http_requests_total", "Answered requests", ["method", "path", "status"], registry=registry
    )
    seconds = Histogram(
        "http_request_duration_seconds", "Time to answer", ["method", "path"], registry=registry
    )
    incidents = Gauge("sentinelops_incidents", "Incidents by status", ["status"], registry=registry)
    waiting = Gauge(
        "sentinelops_approvals_waiting", "Actions waiting for a decision", registry=registry
    )

    @app.middleware("http")
    async def measure(request: Request, call_next) -> Response:
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            # The pattern, not the address: every incident id would become its own metric.
            route = request.scope.get("route")
            path = route.path if route else "unknown"
            method = request.method if route else "unknown"
            requests.labels(method, path, status).inc()
            seconds.labels(method, path).observe(time.perf_counter() - started)

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        async with app.state.session_factory() as session:
            rows = await session.execute(
                select(Incident.status, func.count()).group_by(Incident.status)
            )
            counts = dict(rows.tuples().all())
            open_approvals = await session.scalar(
                select(func.count()).where(
                    Approval.status == ApprovalStatus.PENDING, Approval.expires_at > utc_now()
                )
            )
        for status in IncidentStatus:
            incidents.labels(status).set(counts.get(status, 0))
        waiting.set(open_approvals)
        return Response(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)
