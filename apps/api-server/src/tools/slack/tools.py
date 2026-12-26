"""Post a message to the Slack channel behind an incoming webhook."""

from typing import Any

import httpx
from pydantic import Field

from tools.registry import Tool, ToolArguments, ToolError


class NotifySlackArguments(ToolArguments):
    text: str = Field(min_length=1, max_length=3000)


def escape(text: str) -> str:
    """Show text literally, so it cannot mention @channel or add links."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def slack_tools(client: httpx.AsyncClient, webhook_url: str) -> list[Tool]:
    async def notify_slack(args: NotifySlackArguments) -> dict[str, Any]:
        # Not retried: after a lost answer, a second try could post the message twice.
        # The webhook URL is itself a secret, so errors never include it.
        try:
            response = await client.post(webhook_url, json={"text": escape(args.text)})
        except httpx.HTTPError as exc:
            raise ToolError(f"Slack could not be reached ({type(exc).__name__})") from None
        if not response.is_success:
            raise ToolError(f"Slack answered with status {response.status_code}")
        return {"sent": True}

    return [
        Tool(
            name="notify_slack",
            description="Send a message to the incident Slack channel.",
            arguments=NotifySlackArguments,
            run=notify_slack,
            read_only=False,
        )
    ]
