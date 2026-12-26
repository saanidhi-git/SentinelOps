"""Log queries against the Loki HTTP API."""

from dataclasses import dataclass
from datetime import UTC, datetime

import httpx

from tools.http import JsonReader
from tools.registry import ToolError


@dataclass(frozen=True)
class LogLine:
    time: datetime
    text: str


class LokiClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._reader = JsonReader(client, "Loki")

    async def query_range(
        self, query: str, start: datetime, end: datetime, limit: int
    ) -> list[LogLine]:
        """Return matching lines, newest first."""
        body = await self._reader.get(
            "/loki/api/v1/query_range",
            {
                "query": query,
                "start": start.isoformat(),
                "end": end.isoformat(),
                "limit": limit,
                "direction": "backward",
            },
        )
        try:
            lines = [
                LogLine(datetime.fromtimestamp(int(nanoseconds) / 1e9, UTC), text)
                for stream in body["data"]["result"]
                for nanoseconds, text in stream["values"]
            ]
        except (KeyError, TypeError, ValueError) as exc:
            raise ToolError("Loki returned an unexpected answer") from exc
        return sorted(lines, key=lambda line: line.time, reverse=True)
