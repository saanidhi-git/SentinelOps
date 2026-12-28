import time
import uuid

import pytest
from api_helpers import headers_for, running_api
from core.security.permissions import Role

ALERT = {"title": "OOM", "source": "test", "service": "payment-api", "severity": "high"}
# No real service is contacted: nothing listens on port 1.
OFFLINE = {
    "prometheus_url": "http://127.0.0.1:1",
    "loki_url": "http://127.0.0.1:1",
    "github_owner": "",
    "llm_base_url": "",
    "llm_secondary_base_url": "",
    "llm_local_base_url": "",
    "tool_timeout_seconds": 0.2,
}


@pytest.fixture
def client(database_url):
    with running_api(database_url, **OFFLINE) as test_client:
        test_client.headers.update(headers_for(test_client, Role.OPERATOR))
        yield test_client


def new_incident(client) -> str:
    return client.post("/incidents/webhook", json=ALERT).json()["id"]


def wait_until_finished(client, investigation_id):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        body = client.get(f"/investigations/{investigation_id}").json()
        if body["finished_at"]:
            return body
        time.sleep(0.05)
    raise AssertionError("investigation did not finish")


def test_investigation_runs_in_the_background(client):
    path = f"/incidents/{new_incident(client)}/investigations"
    started = client.post(path)
    assert (started.status_code, started.json()["status"]) == (202, "queued")

    body = wait_until_finished(client, started.json()["id"])
    assert body["status"] == "completed"
    assert body["steps"]["router"]["category"] == "resource"
    # Nothing could be reached, and the result says so instead of looking healthy.
    assert body["steps"]["synthesis"]["quality"] == "missing"
    assert body["steps"]["root_cause"]["verdict"] == "unknown"
    [option] = body["steps"]["remediation"]["options"]
    assert (option["action"]["kind"], option["risk"]) == ("manual", None)

    assert client.post(path).status_code == 202
    assert len(client.get(path).json()) == 2


def test_only_one_at_a_time(client):
    class Idle:
        async def dispatch(self, investigation_id):
            pass

    client.app.state.dispatcher = Idle()
    path = f"/incidents/{new_incident(client)}/investigations"
    assert [client.post(path).status_code for _ in range(2)] == [202, 409]


def test_unreachable_queue_is_reported_and_can_be_retried(client):
    class Broken:
        async def dispatch(self, investigation_id):
            raise ConnectionError("redis is down")

    working, client.app.state.dispatcher = client.app.state.dispatcher, Broken()
    incident_id = new_incident(client)
    path = f"/incidents/{incident_id}/investigations"
    assert client.post(path).status_code == 503
    assert client.get(path).json()[0]["status"] == "failed"
    assert client.get(f"/incidents/{incident_id}").json()["status"] == "failed"

    client.app.state.dispatcher = working
    assert client.post(path).status_code == 202


def test_resolved_or_unknown_incidents_are_refused(client):
    incident_id = new_incident(client)
    client.patch(f"/incidents/{incident_id}/status", json={"status": "resolved"})
    assert client.post(f"/incidents/{incident_id}/investigations").status_code == 409
    assert client.post(f"/incidents/{uuid.uuid4()}/investigations").status_code == 404
    assert client.get(f"/investigations/{uuid.uuid4()}").status_code == 404


def test_viewer_can_read_but_not_start(client):
    incident_id = new_incident(client)
    viewer = headers_for(client, Role.VIEWER)
    path = f"/incidents/{incident_id}/investigations"
    assert client.post(path, headers=viewer).status_code == 403
    assert client.get(path, headers=viewer).status_code == 200
