import json
import uuid

import httpx
from approval_helpers import suggestion
from db.models import Approval
from orchestration.notifications import slack_notifier
from tools.registry import ToolRegistry
from tools.slack.tools import slack_tools


def slack(status=200):
    messages = []

    def handle(request):
        messages.append(json.loads(request.content)["text"])
        return httpx.Response(status)

    tools = ToolRegistry()
    http = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    tools.add(*slack_tools(http, "https://hooks.slack.test/x"))
    return tools, messages


APPROVAL = Approval(
    id=uuid.uuid4(),
    incident_id=uuid.UUID(int=7),
    options=[suggestion("restart_service"), suggestion("scale_out")],
)


async def test_message_names_the_actions_and_links_to_the_incident():
    tools, messages = slack()
    await slack_notifier(tools, "https://ops.test/")(APPROVAL)
    assert messages == [
        "Approval needed: restart_service or scale_out\n"
        "https://ops.test/incidents/00000000-0000-0000-0000-000000000007"
    ]


async def test_link_is_left_out_without_an_address():
    tools, messages = slack()
    await slack_notifier(tools, "")(APPROVAL)
    assert messages == ["Approval needed: restart_service or scale_out"]


async def test_broken_slack_does_not_stop_anything():
    tools, messages = slack(status=500)
    await slack_notifier(tools, "")(APPROVAL)
    assert len(messages) == 1


def test_nobody_is_notified_without_slack():
    assert slack_notifier(ToolRegistry(), "") is None
