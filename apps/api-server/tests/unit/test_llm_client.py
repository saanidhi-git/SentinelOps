import json

import httpx
import pytest
from core.llm_client import LLMError, LLMUnavailableError
from llm_helpers import GOOD, FakeProvider, Reply, completion


async def ask(answer):
    provider = FakeProvider("main", answer)
    return provider, await provider.client.generate("Be brief", "Hi", Reply)


@pytest.mark.parametrize("content", [GOOD, f"```json\n{GOOD}\n```", f"```\n{GOOD}```"])
async def test_answer_is_parsed(content):
    provider, reply = await ask(completion(content))
    assert reply == Reply(text="hello")

    [request] = provider.requests
    assert request.url.path == "/v1/chat/completions"
    body = json.loads(request.content)
    assert body["model"] == "main-model"
    assert body["messages"][1] == {"role": "user", "content": "Hi"}


@pytest.mark.parametrize(
    "answer",
    [
        httpx.ConnectError("x"),
        httpx.ReadTimeout("x"),
        httpx.Response(500),
        httpx.Response(401),
    ],
)
async def test_failing_provider_is_unavailable(answer):
    with pytest.raises(LLMUnavailableError):
        await ask(answer)


@pytest.mark.parametrize(
    "answer",
    [
        completion("not json"),
        completion('{"wrong": 1}'),
        completion(None),
        completion(GOOD, finish_reason="length"),
        httpx.Response(200, json={"choices": []}),
        httpx.Response(200, text="<html>"),
    ],
)
async def test_unusable_answer_does_not_mean_provider_is_down(answer):
    with pytest.raises(LLMError) as error:
        await ask(answer)
    assert not isinstance(error.value, LLMUnavailableError)
