import uuid
from datetime import timedelta

import pytest
from api_helpers import headers_for, running_api
from approval_helpers import finish_with, new_incident, suggestion
from core.security.permissions import Role


class FakeExecutor:
    def __init__(self):
        self.sent = []

    async def send(self, request_id, action):
        self.sent.append((str(request_id), action.kind, action.parameters))
        return "accepted", "Receiver answered with status 202"


@pytest.fixture
def client(database_url):
    with running_api(database_url) as test_client:
        test_client.headers.update(headers_for(test_client, Role.OPERATOR))
        test_client.app.state.executor = FakeExecutor()
        yield test_client


def investigated(client, *options, incident_id=None, **settings) -> str:
    """Returns the incident id."""

    async def run():
        sessions = client.app.state.session_factory
        incident = incident_id or await new_incident(sessions)
        await finish_with(sessions, incident, *options, **settings)
        return incident

    return client.portal.call(run)


def incident_status(client, incident_id):
    return client.get(f"/incidents/{incident_id}").json()["status"]


def newest_approval(client, incident_id):
    return client.get(f"/incidents/{incident_id}/approvals").json()[0]


def approve(client, approval, option=0, **options):
    return client.post(
        f"/approvals/{approval['id']}/approve", json={"option": option}, **options
    )


def test_approved_option_is_carried_out_once(client):
    incident_id = investigated(client, suggestion("scale_out"), suggestion("restart_service"))
    assert incident_status(client, incident_id) == "awaiting_approval"
    [approval] = client.get("/approvals").json()
    assert client.app.state.executor.sent == []

    done = approve(client, approval, option=1).json()
    assert (done["status"], done["chosen_option"]) == ("accepted", 1)
    assert done["decided_by"]
    expected = (approval["id"], "restart_service", {"service": "payment-api"})
    assert client.app.state.executor.sent == [expected]
    # Not resolved: a person still has to check that it helped.
    assert incident_status(client, incident_id) == "investigating"

    assert approve(client, approval).status_code == 409
    assert client.app.state.executor.sent == [expected]
    assert client.get("/approvals").json() == []


def test_rejected_action_is_never_sent(client):
    incident_id = investigated(client, suggestion())
    approval = newest_approval(client, incident_id)
    path = f"/approvals/{approval['id']}/reject"
    rejected = client.post(path, json={"note": "Too busy now"}).json()
    assert (rejected["status"], rejected["note"]) == ("rejected", "Too busy now")
    assert approve(client, approval).status_code == 409
    assert client.app.state.executor.sent == []


def test_expired_approval_is_refused(client):
    incident_id = investigated(client, suggestion(), lifetime=timedelta(seconds=-1))
    assert client.get("/approvals").json() == []
    answer = approve(client, newest_approval(client, incident_id))
    assert answer.status_code == 409
    assert "expired" in answer.json()["error"]["message"]
    assert client.app.state.executor.sent == []


@pytest.mark.parametrize("target", ["resolved", "investigating"])
def test_approval_is_withdrawn_when_the_incident_moves_on(client, target):
    incident_id = investigated(client, suggestion())
    approval = newest_approval(client, incident_id)
    client.patch(f"/incidents/{incident_id}/status", json={"status": target})
    assert client.get("/approvals").json() == []
    assert approve(client, approval).status_code == 409
    assert newest_approval(client, incident_id)["status"] == "withdrawn"
    assert client.app.state.executor.sent == []


def test_new_investigation_replaces_the_old_question(client):
    incident_id = investigated(client, suggestion("restart_service"))
    old = newest_approval(client, incident_id)
    investigated(client, suggestion("scale_out"), incident_id=uuid.UUID(str(incident_id)))
    [current] = client.get("/approvals").json()
    assert current["options"][0]["action"]["kind"] == "scale_out"
    assert approve(client, old).status_code == 409
    assert approve(client, current).status_code == 200


def test_high_risk_needs_an_admin(client):
    approval = newest_approval(client, investigated(client, suggestion(level="high")))
    assert approve(client, approval).status_code == 403
    assert client.app.state.executor.sent == []
    assert approve(client, approval, headers=headers_for(client, Role.ADMIN)).status_code == 200


def test_viewer_can_look_but_not_decide(client):
    approval = newest_approval(client, investigated(client, suggestion()))
    viewer = headers_for(client, Role.VIEWER)
    assert client.get("/approvals", headers=viewer).status_code == 200
    assert approve(client, approval, headers=viewer).status_code == 403
    path = f"/approvals/{approval['id']}/reject"
    assert client.post(path, json={}, headers=viewer).status_code == 403


def test_option_must_be_named_and_exist(client):
    approval = newest_approval(client, investigated(client, suggestion()))
    assert client.post(f"/approvals/{approval['id']}/approve", json={}).status_code == 422
    assert approve(client, approval, option=-1).status_code == 422
    assert approve(client, approval, option=1).status_code == 404
    assert approve(client, {"id": uuid.uuid4()}).status_code == 404


def test_without_a_receiver_a_person_carries_it_out(client):
    client.app.state.executor = None
    approval = newest_approval(client, investigated(client, suggestion()))
    assert approve(client, approval).json()["status"] == "manual"


def test_manual_steps_ask_nobody(client):
    incident_id = investigated(client, suggestion("manual"))
    assert incident_status(client, incident_id) == "investigating"
    assert client.get("/approvals").json() == []


def test_decision_and_result_are_in_the_audit_log(client):
    approval = newest_approval(client, investigated(client, suggestion()))
    approve(client, approval)
    entries = client.get("/audit", headers=headers_for(client, Role.ADMIN)).json()
    found = {entry["action"]: entry for entry in entries if entry["target"] == approval["id"]}
    assert set(found) == {"action.approved", "action.sent"}
    assert found["action.approved"]["details"]["parameters"] == {"service": "payment-api"}
    assert found["action.sent"]["details"]["status"] == "accepted"
