"""Read JSON from another service, retrying short outages."""

import asyncio
from typing import Any

import httpx

from tools.registry import ToolError

_RETRY_STATUSES = {429, 502, 503, 504}


class JsonReader:
    def __init__(
        self, client: httpx.AsyncClient, name: str, *, attempts: int = 3, backoff: float = 0.3
    ) -> None:
        self._client = client
        self._name = name
        self._attempts = attempts
        self._backoff = backoff

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        problem = ""
        for attempt in range(self._attempts):
            if attempt:
                await asyncio.sleep(self._backoff * 2 ** (attempt - 1))
            try:
                response = await self._client.get(path, params=params)
            except httpx.TransportError as exc:
                problem = f"{self._name} could not be reached ({type(exc).__name__})"
                continue
            if response.status_code in _RETRY_STATUSES:
                problem = f"{self._name} answered with status {response.status_code}"
                continue
            if not response.is_success:
                raise ToolError(f"{self._name} answered with status {response.status_code}")
            try:
                return response.json()
            except ValueError as exc:
                raise ToolError(f"{self._name} did not return JSON") from exc
        raise ToolError(problem)
