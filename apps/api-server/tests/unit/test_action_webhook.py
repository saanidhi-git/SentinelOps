import json
import uuid

import httpx
import pytest
from agents.remediation_agent.playbook import Action, ActionKind
from execution.webhook import ActionWebhook, sign

SECRET = "s" * 32
REQUEST_ID = uuid.uuid4()
RESTART = Action(
    kind=ActionKind.RESTART, title="", reason="", parameters={"service": "payment-api"}
)


async def send(answer):
    requests = []

    def handler(request):
        requests.append(request)
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(answer, headers={"Location": "http://elsewhere.test"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
        outcome = await ActionWebhook(http, "http://ops.test/actions", SECRET).send(
            REQUEST_ID, RESTART
        )
    assert len(requests) == 1, "an action must never be sent twice"
    return outcome, requests[0]


async def test_receiver_can_verify_what_was_approved():
    (status, _), request = await send(202)
    assert status == "accepted"
    assert json.loads(request.content) == {
        "id": str(REQUEST_ID),
        "action": "restart_service",
        "parameters": {"service": "payment-api"},
    }
    timestamp = request.headers["X-SentinelOps-Timestamp"]
    signature = request.headers["X-SentinelOps-Signature"]
    assert signature == sign(SECRET, timestamp, request.content)
    assert signature != sign(SECRET, timestamp, request.content + b" ")
    assert signature != sign(SECRET, "0", request.content)


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        (403, "failed"),
        (302, "failed"),
        (httpx.ConnectError("refused"), "failed"),
        # The receiver may have acted before the connection or its answer broke.
        (500, "unknown"),
        (httpx.ReadTimeout("slow"), "unknown"),
    ],
)
async def test_unclear_results_are_not_called_failures(answer, status):
    (actual, message), _ = await send(answer)
    assert actual == status
    assert message
