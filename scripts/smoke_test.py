"""Walk one made-up incident through a running system, the way a person would.

Usage: python scripts/smoke_test.py [--monitoring]

Needs the demo monitoring, and the password of the user "admin" in SMOKE_PASSWORD.
--monitoring also checks that Prometheus and Grafana work. Only for test systems: it creates
an incident and approves an action.
"""

import argparse
import os
import sys
import time
from collections.abc import Callable
from typing import Any

import httpx

DASHBOARD = os.environ.get("DASHBOARD", "http://localhost:3000")
PROMETHEUS = "http://localhost:9090"
GRAFANA = "http://localhost:3001"


def wait_for(what: str, check: Callable[[], Any], seconds: float = 120) -> Any:
    """Try until the check gives something."""
    deadline = time.monotonic() + seconds
    problem = "no result"
    while time.monotonic() < deadline:
        try:
            if result := check():
                print(f"ok    {what}")
                return result
        except (httpx.HTTPError, KeyError, IndexError) as exc:
            problem = f"{type(exc).__name__}: {exc}"
        time.sleep(1)
    sys.exit(f"FAILED {what}: {problem}")


def investigate_and_approve(password: str) -> None:
    # Changes are only accepted from the dashboard's own pages.
    headers = {"Origin": DASHBOARD}
    with httpx.Client(base_url=DASHBOARD, headers=headers, timeout=30) as http:

        def api(method: str, path: str, **body: Any) -> Any:
            answer = http.request(method, f"/api/backend/{path}", json=body or None)
            answer.raise_for_status()
            return answer.json()

        def sign_in() -> bool:
            body = {"username": "admin", "password": password}
            return http.post("/api/session", json=body).raise_for_status().status_code == 204

        wait_for("sign in through the dashboard", sign_in)
        incident = api(
            "POST",
            "incidents/webhook",
            title="Payments fail",
            service="payment-api",
            severity="high",
            source="smoke test",
        )
        path = f"incidents/{incident['id']}"
        started = api("POST", f"{path}/investigations")

        def finished() -> dict | None:
            found = api("GET", f"investigations/{started['id']}")
            return found if found["finished_at"] else None

        result = wait_for("investigation finished", finished)
        assert result["status"] == "completed", result["error"]
        cause = result["steps"]["root_cause"]
        assert cause["cause"]["kind"] == "change", cause
        assert result["steps"]["memory"]["problems"] == [], result["steps"]["memory"]
        print("ok    the bad deployment was found, and the memory works")

        [approval] = api("GET", f"{path}/approvals")
        decided = api("POST", f"approvals/{approval['id']}/approve", option=0)
        assert decided["status"] in ("manual", "accepted"), decided
        assert api("PATCH", f"{path}/status", status="resolved")["status"] == "resolved"
        review = api("PUT", f"{path}/review", cause="change", explanation="Smoke test")
        assert review["assessment"] == "correct", review
        print("ok    approved, resolved and reviewed")


def check_monitoring() -> None:
    def query(expression: str) -> list:
        answer = httpx.get(f"{PROMETHEUS}/api/v1/query", params={"query": expression})
        return answer.raise_for_status().json()["data"]["result"]

    wait_for("Prometheus counts requests", lambda: query('http_requests_total{status="201"}'))
    wait_for("Prometheus counts incidents", lambda: query("sentinelops_incidents"))

    login = ("admin", os.environ["GRAFANA_PASSWORD"])

    def dashboard() -> bool:
        path = f"{GRAFANA}/api/dashboards/uid/sentinelops"
        return httpx.get(path, auth=login).raise_for_status().is_success

    wait_for("Grafana has the dashboard", dashboard)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Try out a running system")
    parser.add_argument("--monitoring", action="store_true", help="also check Prometheus, Grafana")
    options = parser.parse_args()
    if not os.environ.get("SMOKE_PASSWORD"):
        sys.exit("Set SMOKE_PASSWORD to the password of the user admin")
    investigate_and_approve(os.environ["SMOKE_PASSWORD"])
    if options.monitoring:
        check_monitoring()
    print("Everything works")
