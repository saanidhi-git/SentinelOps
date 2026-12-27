"""Build the tool registry from settings and close its connections afterwards."""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager

import httpx
from core.config import Settings

from tools.github.client import GitHubClient
from tools.github.tools import github_tools
from tools.loki.client import LokiClient
from tools.loki.tools import loki_tools
from tools.prometheus.client import PrometheusClient
from tools.prometheus.tools import prometheus_tools
from tools.registry import ToolRegistry
from tools.slack.tools import slack_tools


@asynccontextmanager
async def open_tools(settings: Settings) -> AsyncIterator[ToolRegistry]:
    registry = ToolRegistry(timeout_seconds=settings.tool_timeout_seconds)
    # Shorter than the limit for a whole tool call, which leaves time for a retry.
    timeout = settings.tool_timeout_seconds / 3

    async with AsyncExitStack() as stack:

        async def connect(base_url: str = "", **options) -> httpx.AsyncClient:
            client = httpx.AsyncClient(base_url=base_url, timeout=timeout, **options)
            return await stack.enter_async_context(client)

        prometheus = PrometheusClient(await connect(settings.prometheus_url))
        loki = LokiClient(await connect(settings.loki_url))
        registry.add(*prometheus_tools(prometheus), *loki_tools(loki))

        if settings.github_owner:
            headers = {"Accept": "application/vnd.github+json"}
            if token := settings.github_token.get_secret_value():
                headers["Authorization"] = f"Bearer {token}"
            github = await connect(settings.github_api_url, headers=headers)
            registry.add(*github_tools(GitHubClient(github, settings.github_owner)))

        if webhook := settings.slack_webhook_url.get_secret_value():
            registry.add(*slack_tools(await connect(), webhook))

        yield registry
