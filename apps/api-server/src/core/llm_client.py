"""Ask one OpenAI-compatible provider for an answer that fits a Pydantic model."""

import json
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

Answer = TypeVar("Answer", bound=BaseModel)


class LLMError(Exception):
    """The provider gave no usable answer."""


class LLMUnavailableError(LLMError):
    """The provider itself is failing, so calling it again soon is pointless."""


class LLMClient:
    def __init__(self, http: httpx.AsyncClient, *, name: str, model: str) -> None:
        self._http = http
        self.name = name
        self.model = model

    async def generate(self, system: str, user: str, answer_type: type[Answer]) -> Answer:
        schema = json.dumps(answer_type.model_json_schema())
        payload = {
            "model": self.model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": f"{system}\n\nReply only with JSON matching this schema:\n{schema}",
                },
                {"role": "user", "content": user},
            ],
        }
        try:
            response = await self._http.post("chat/completions", json=payload)
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"could not be reached ({type(exc).__name__})") from exc
        if not response.is_success:
            raise LLMUnavailableError(f"answered with status {response.status_code}")
        return self._parse(response, answer_type)

    @staticmethod
    def _parse(response: httpx.Response, answer_type: type[Answer]) -> Answer:
        try:
            choice = response.json()["choices"][0]
            content = choice["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMError("sent an unexpected response") from exc
        if choice.get("finish_reason") == "length":
            raise LLMError("was cut off before finishing")
        if not isinstance(content, str):
            raise LLMError("sent no text")
        try:
            return answer_type.model_validate_json(_without_code_fence(content))
        except ValidationError as exc:
            raise LLMError("answer did not match the expected format") from exc


def _without_code_fence(text: str) -> str:
    """Some models wrap JSON in ``` even when told not to."""
    text = text.strip()
    if text.startswith("```") and text.endswith("```"):
        text = text[3:-3].removeprefix("json")
    return text.strip()
