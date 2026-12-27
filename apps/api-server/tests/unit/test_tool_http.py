import httpx
import pytest
from tool_helpers import fake_client
from tools.http import JsonReader
from tools.registry import ToolError


def reader(*answers):
    """Give one answer per request and count the requests made."""
    calls = []

    def handler(request):
        answer = answers[len(calls)]
        calls.append(request)
        if isinstance(answer, Exception):
            raise answer
        return answer

    return JsonReader(fake_client(handler), "Loki", backoff=0), calls


async def test_short_outage_is_retried():
    json_reader, calls = reader(
        httpx.ConnectError("refused"), httpx.Response(503), httpx.Response(200, json={"a": 1})
    )
    assert await json_reader.get("/x") == {"a": 1}
    assert len(calls) == 3


async def test_gives_up_after_the_last_attempt():
    json_reader, calls = reader(*[httpx.Response(503)] * 3)
    with pytest.raises(ToolError, match="Loki answered with status 503"):
        await json_reader.get("/x")
    assert len(calls) == 3


async def test_client_errors_are_not_retried():
    json_reader, calls = reader(httpx.Response(401))
    with pytest.raises(ToolError, match="401"):
        await json_reader.get("/x")
    assert len(calls) == 1


async def test_non_json_answer_is_an_error():
    json_reader, _ = reader(httpx.Response(200, text="<html>"))
    with pytest.raises(ToolError, match="did not return JSON"):
        await json_reader.get("/x")
