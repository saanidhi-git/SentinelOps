"""Fake LLM providers for tests."""

import httpx
from core.llm_client import LLMClient
from pydantic import BaseModel


class Reply(BaseModel):
    text: str


GOOD = '{"text": "hello"}'


def completion(content, finish_reason="stop") -> httpx.Response:
    choice = {"message": {"content": content}, "finish_reason": finish_reason}
    return httpx.Response(200, json={"choices": [choice]})


class FakeProvider:
    """Answers with whatever `answer` currently holds and records every request."""

    def __init__(self, name: str, answer: httpx.Response | Exception) -> None:
        self.answer = answer
        self.requests: list[httpx.Request] = []
        transport = httpx.MockTransport(self._handle)
        http = httpx.AsyncClient(base_url="http://llm.test/v1", transport=transport)
        self.client = LLMClient(http, name=name, model=f"{name}-model")

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if isinstance(self.answer, Exception):
            raise self.answer
        # A fresh copy, because a response object can only be sent once.
        return httpx.Response(self.answer.status_code, content=self.answer.content)
