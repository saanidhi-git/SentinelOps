"""Ask one OpenAI-compatible provider for an answer that fits a Pydantic model."""

import json
from typing import Any, TypeVar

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
        self._supports_schema = True

    async def generate(self, system: str, user: str, answer_type: type[Answer]) -> Answer:
        schema = answer_type.model_json_schema()
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {
                    "role": "system",
                    "content": f"{system}\n\nReply only with JSON matching this schema:\n"
                    + json.dumps(schema),
                },
                {"role": "user", "content": user},
            ],
        }
        response = None
        if self._supports_schema:
            # Small models often break the format unless the provider enforces it.
            enforced = {"name": answer_type.__name__, "schema": schema}
            response = await self._post(payload, {"type": "json_schema", "json_schema": enforced})
        if response is None or response.status_code in (400, 422):
            response = await self._post(payload, {"type": "json_object"})
            if response.is_success:
                self._supports_schema = False
        if not response.is_success:
            raise LLMUnavailableError(f"answered with status {response.status_code}")
        return self._parse(response, answer_type)

    async def _post(self, payload: dict[str, Any], response_format: dict) -> httpx.Response:
        body = payload | {"response_format": response_format}
        try:
            return await self._http.post("chat/completions", json=body)
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"could not be reached ({type(exc).__name__})") from exc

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
