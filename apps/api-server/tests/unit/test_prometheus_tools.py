import httpx
import pytest
from tool_helpers import fake_client
from tools.prometheus.client import PrometheusClient
from tools.prometheus.tools import Metric, prometheus_tools, summarize
from tools.registry import ToolRegistry


def test_summary_compares_with_the_period_before():
    summary = summarize(before=[1, 1], current=[2, 4])
    assert (summary["average"], summary["latest"], summary["maximum"]) == (3, 4, 4)
    assert summary["change_ratio"] == 3


def test_summary_without_data_or_baseline():
    assert summarize([1], []) == {"has_data": False}
    assert summarize([], [1])["change_ratio"] is None
    assert summarize([0, 0], [1])["change_ratio"] is None


@pytest.mark.parametrize("metric", list(Metric))
async def test_tool_queries_the_right_service_and_windows(metric):
    seen = []

    def handler(request):
        seen.append(request.url.params)
        value = "0.4" if len(seen) == 1 else "0.1"
        series = {"metric": {}, "values": [[1, value]]}
        return httpx.Response(200, json={"data": {"result": [series]}})

    registry = ToolRegistry()
    registry.add(*prometheus_tools(PrometheusClient(fake_client(handler))))
    result = await registry.execute(
        "get_service_metric", {"service": "payment-api", "metric": metric, "minutes": 10}
    )

    assert result.ok
    assert result.data["change_ratio"] == pytest.approx(4)
    assert all('service="payment-api"' in params["query"] for params in seen)
    assert float(seen[1]["end"]) == pytest.approx(float(seen[0]["start"]))
