"""Search one service's logs and summarize what repeats."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import Field

from tools.loki.client import LogLine, LokiClient
from tools.loki.patterns import group_lines
from tools.redact import redact
from tools.registry import ServiceName, Tool, ToolArguments

_MAX_LINES = 1000
_MAX_LINE_LENGTH = 500
_ERROR_WORDS = '|~ "(?i)(error|exception|fatal|panic|timeout|refused)"'


class SearchLogsArguments(ToolArguments):
    service: ServiceName
    minutes: int = Field(default=30, ge=1, le=360, description="How far back to look")
    contains: str = Field(default="", max_length=200, description="Exact text a line must contain")
    errors_only: bool = True
    max_patterns: int = Field(default=10, ge=1, le=50)


def build_query(args: SearchLogsArguments) -> str:
    query = f'{{service="{args.service}"}}'
    if args.errors_only:
        query += f" {_ERROR_WORDS}"
    if args.contains:
        # A JSON string is also a valid LogQL string, so quotes cannot end it early.
        query += f" |= {json.dumps(args.contains)}"
    return query


def loki_tools(client: LokiClient) -> list[Tool]:
    async def search_logs(args: SearchLogsArguments) -> dict[str, Any]:
        now = datetime.now(UTC)
        found = await client.query_range(
            build_query(args), now - timedelta(minutes=args.minutes), now, _MAX_LINES
        )
        # Redact first: cutting a line could leave half a secret that no rule recognizes.
        lines = [LogLine(line.time, redact(line.text)[:_MAX_LINE_LENGTH]) for line in found]
        patterns = group_lines(lines)
        return {
            "service": args.service,
            "minutes": args.minutes,
            "lines_found": len(lines),
            "more_lines_exist": len(lines) >= _MAX_LINES,
            "patterns_found": len(patterns),
            "patterns": [
                {
                    "example": pattern.example,
                    "count": pattern.count,
                    "first_seen": pattern.first_seen.isoformat(),
                    "last_seen": pattern.last_seen.isoformat(),
                }
                for pattern in patterns[: args.max_patterns]
            ],
        }

    return [
        Tool(
            name="search_logs",
            description="Search a service's recent logs. Similar lines are grouped and counted.",
            arguments=SearchLogsArguments,
            run=search_logs,
        )
    ]
