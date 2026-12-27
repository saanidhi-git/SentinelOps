from datetime import UTC, datetime, timedelta

import pytest
from tool_helpers import json_client
from tools.prometheus.client import PrometheusClient, Series
from tools.registry import ToolError

END = datetime(2026, 1, 1, tzinfo=UTC)
START = END - timedelta(minutes=5)


async def test_series_are_parsed_without_nan():
    seen = []
    points = [[1, "0.5"], [2, "NaN"], [3, "+Inf"], [4, "2"]]
    body = {"data": {"result": [{"metric": {"service": "api"}, "values": points}]}}
    client = PrometheusClient(json_client(body, seen))

    assert await client.query_range("up", START, END, 15) == [Series({"service": "api"}, [0.5, 2])]
    params = seen[0].url.params
    assert (params["query"], params["step"]) == ("up", "15")
    assert float(params["end"]) - float(params["start"]) == 300


@pytest.mark.parametrize("body", [{}, {"data": None}, [], {"data": {"result": [{}]}}])
async def test_unexpected_answer_is_an_error(body):
    with pytest.raises(ToolError, match="unexpected answer"):
        await PrometheusClient(json_client(body)).query_range("up", START, END, 15)
