"""Read the simulation through the real tools."""

import httpx
import pytest
from simulation.monitoring import create_monitoring
from simulation.scenario import Scenario
from tools.github.client import GitHubClient
from tools.github.tools import github_tools
from tools.loki.client import LokiClient
from tools.loki.tools import loki_tools
from tools.prometheus.client import PrometheusClient
from tools.prometheus.tools import prometheus_tools
from tools.registry import ToolRegistry

SCENARIO = {
    "name": "x",
    "title": "x",
    "service": "api",
    "cause": "change",
    "started": 30,
    "metrics": {"error_rate": [0.01, 0.4]},
    "logs": [{"text": "ERROR boom", "count": 20, "from": 10}],
    "deployments": [
        {"at": 300, "message": "Old", "files": ["a.py"]},
        {"at": 12, "message": "New", "files": ["config/app.toml"], "state": "failure"},
    ],
}


@pytest.fixture
async def ask():
    broken = {"service": "broken", "name": "y", "unavailable": ["prometheus", "loki", "github"]}
    app = create_monitoring(
        [Scenario.model_validate(SCENARIO), Scenario.model_validate(SCENARIO | broken)]
    )
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://sim") as http:
        tools = ToolRegistry()
        tools.add(
            *prometheus_tools(PrometheusClient(http)),
            *loki_tools(LokiClient(http)),
            *github_tools(GitHubClient(http, "me")),
        )
        yield lambda name, **arguments: tools.execute(name, arguments)


async def test_metric_rises_when_the_problem_starts(ask):
    data = (await ask("get_service_metric", service="api", metric="error_rate")).data
    assert data["average_before"] == pytest.approx(0.01, abs=0.01)
    assert data["average"] == pytest.approx(0.4, abs=0.01)


async def test_other_metrics_stay_normal(ask):
    data = (await ask("get_service_metric", service="api", metric="cpu")).data
    assert data["change_ratio"] == 1


async def test_logs_can_be_filtered_and_have_a_beginning(ask):
    [pattern] = (await ask("search_logs", service="api")).data["patterns"]
    assert (pattern["example"], pattern["count"]) == ("ERROR boom", 20)
    everything = (await ask("search_logs", service="api", errors_only=False)).data
    assert everything["patterns_found"] == 2
    assert (await ask("search_logs", service="api", minutes=1)).data["lines_found"] == 2


async def test_deployments_and_commits(ask):
    found = (await ask("get_recent_deployments", service="api")).data["deployments"]
    assert [item["state"] for item in found] == ["failure", "success"]
    commit = (await ask("get_commit_changes", service="api", sha=found[0]["sha"][:7])).data
    assert (commit["message"], commit["files"][0]["path"]) == ("New", "config/app.toml")
    assert not (await ask("get_commit_changes", service="api", sha="0000000")).ok


async def test_unknown_service_has_no_data(ask):
    metric = await ask("get_service_metric", service="other", metric="cpu")
    assert metric.data["has_data"] is False
    assert (await ask("search_logs", service="other")).data["lines_found"] == 0
    assert not (await ask("get_recent_deployments", service="other")).ok


async def test_simulated_outage(ask):
    assert not (await ask("get_service_metric", service="broken", metric="cpu")).ok
    assert not (await ask("search_logs", service="broken")).ok
    assert not (await ask("get_recent_deployments", service="broken")).ok
