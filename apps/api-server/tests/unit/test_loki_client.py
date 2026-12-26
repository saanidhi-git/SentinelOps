from datetime import UTC, datetime, timedelta

import pytest
from tool_helpers import json_client
from tools.loki.client import LokiClient
from tools.registry import ToolError

END = datetime(2026, 1, 1, tzinfo=UTC)
START = END - timedelta(minutes=5)


async def test_lines_from_all_streams_are_newest_first():
    streams = [
        {"stream": {}, "values": [["1000000000", "old"], ["3000000000", "new"]]},
        {"stream": {}, "values": [["2000000000", "middle"]]},
    ]
    seen = []
    client = LokiClient(json_client({"data": {"result": streams}}, seen))
    lines = await client.query_range('{service="api"}', START, END, 50)

    assert [line.text for line in lines] == ["new", "middle", "old"]
    assert lines[0].time == datetime(1970, 1, 1, 0, 0, 3, tzinfo=UTC)
    assert seen[0].url.params["limit"] == "50"


async def test_unexpected_answer_is_an_error():
    with pytest.raises(ToolError, match="unexpected answer"):
        await LokiClient(json_client({"status": "ok"})).query_range("{}", START, END, 1)
