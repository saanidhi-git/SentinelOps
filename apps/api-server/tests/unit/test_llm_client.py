import json

import httpx
import pytest
from core.llm_client import LLMClient, LLMError, LLMUnavailableError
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


async def test_provider_is_asked_to_enforce_the_schema():
    provider, _ = await ask(completion(GOOD))
    response_format = json.loads(provider.requests[0].content)["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["schema"] == Reply.model_json_schema()


async def test_provider_without_schema_support_still_works():
    formats = []

    def handler(request):
        formats.append(json.loads(request.content)["response_format"]["type"])
        return httpx.Response(400) if formats[-1] == "json_schema" else completion(GOOD)

    http = httpx.AsyncClient(base_url="http://llm.test/v1", transport=httpx.MockTransport(handler))
    client = LLMClient(http, name="old", model="m")
    for _ in range(2):
        assert (await client.generate("Be brief", "Hi", Reply)).text == "hello"
    # The second call already knows not to try.
    assert formats == ["json_schema", "json_object", "json_object"]
