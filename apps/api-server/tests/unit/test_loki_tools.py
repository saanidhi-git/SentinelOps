from tool_helpers import json_client
from tools.loki.client import LokiClient
from tools.loki.tools import SearchLogsArguments, build_query, loki_tools
from tools.registry import ToolRegistry


def test_search_text_cannot_escape_the_query():
    args = SearchLogsArguments(service="api", contains='x" | json | "', errors_only=False)
    assert build_query(args) == '{service="api"} |= "x\\" | json | \\""'


async def test_logs_are_grouped_and_redacted():
    values = [
        ["3000000000", "login failed for asha@example.com attempt 3"],
        ["2000000000", "login failed for ravi@example.com attempt 1"],
        ["1000000000", "error " + "x" * 5000],
    ]
    registry = ToolRegistry()
    body = {"data": {"result": [{"stream": {}, "values": values}]}}
    registry.add(*loki_tools(LokiClient(json_client(body))))
    result = await registry.execute("search_logs", {"service": "auth", "max_patterns": 1})

    assert result.ok
    assert (result.data["lines_found"], result.data["patterns_found"]) == (3, 2)
    assert result.data["more_lines_exist"] is False
    [pattern] = result.data["patterns"]
    assert pattern["count"] == 2
    assert "example.com" not in str(result.data)
