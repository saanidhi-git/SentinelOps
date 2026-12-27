import json

import httpx
from tool_helpers import fake_client
from tools.registry import ToolRegistry
from tools.slack.tools import slack_tools

WEBHOOK = "http://slack.test/services/secret-path"


async def notify(handler, *, allow_writes=True):
    registry = ToolRegistry()
    registry.add(*slack_tools(fake_client(handler), WEBHOOK))
    arguments = {"text": "<!channel> payment-api is down"}
    return await registry.execute("notify_slack", arguments, allow_writes=allow_writes)


async def test_message_is_sent_without_mentions():
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return httpx.Response(200, text="ok")

    assert (await notify(handler)).ok
    assert sent == [{"text": "&lt;!channel&gt; payment-api is down"}]


async def test_nothing_is_sent_without_approval():
    def handler(request):
        raise AssertionError("must not be called")

    assert "not approved" in (await notify(handler, allow_writes=False)).error


async def test_errors_do_not_reveal_the_webhook():
    def handler(request):
        raise httpx.ConnectError(f"cannot reach {request.url}")

    result = await notify(handler)
    assert result.error == "Slack could not be reached (ConnectError)"
