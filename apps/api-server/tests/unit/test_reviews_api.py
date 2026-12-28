import uuid

import pytest
from api_helpers import headers_for, running_api
from core.security.permissions import Role
from review_helpers import BAD_DEPLOYMENT, add_incident, investigate, resolve

REVIEW = {"cause": "change", "explanation": "The new timeout was too short."}


@pytest.fixture
def client(database_url):
    with running_api(database_url) as test_client:
        test_client.headers.update(headers_for(test_client, Role.OPERATOR))
        yield test_client


@pytest.fixture
def resolved(client):
    async def run():
        sessions = client.app.state.session_factory
        incident_id = await add_incident(sessions)
        await investigate(sessions, incident_id, *BAD_DEPLOYMENT)
        await resolve(sessions, incident_id)
        return incident_id

    return client.portal.call(run)


def test_review_can_be_written_read_and_replaced(client, resolved):
    path = f"/incidents/{resolved}/review"
    assert client.get(path).status_code == 404
    saved = client.put(path, json=REVIEW)
    assert (saved.status_code, saved.json()["assessment"]) == (200, "correct")
    client.put(path, json=REVIEW | {"cause": "something_else"})
    assert client.get(path).json()["assessment"] == "wrong"
    assert client.get("/reviews/accuracy").json()["verdicts"] == {"likely": {"wrong": 1}}


@pytest.mark.parametrize(
    "wrong", [{"cause": "errors"}, {"cause": "aliens"}, {"explanation": "  "}]
)
def test_unusable_reviews_are_refused(client, resolved, wrong):
    path = f"/incidents/{resolved}/review"
    assert client.put(path, json=REVIEW | wrong).status_code == 422


def test_postmortem_is_markdown(client, resolved):
    answer = client.get(f"/incidents/{resolved}/postmortem")
    assert answer.status_code == 200
    assert answer.headers["content-type"] == "text/markdown; charset=utf-8"
    assert answer.text.startswith("# Postmortem: Payments fail\n")


def test_open_and_unknown_incidents(client):
    open_id = client.portal.call(add_incident, client.app.state.session_factory)
    assert client.put(f"/incidents/{open_id}/review", json=REVIEW).status_code == 409
    assert client.get(f"/incidents/{open_id}/postmortem").status_code == 409
    assert client.put(f"/incidents/{uuid.uuid4()}/review", json=REVIEW).status_code == 404
    assert client.get(f"/incidents/{uuid.uuid4()}/postmortem").status_code == 404


def test_viewer_can_read_but_not_review(client, resolved):
    viewer = headers_for(client, Role.VIEWER)
    path = f"/incidents/{resolved}/review"
    assert client.put(path, json=REVIEW, headers=viewer).status_code == 403
    assert client.get("/reviews/accuracy", headers=viewer).status_code == 200
    assert client.get(f"/incidents/{resolved}/postmortem", headers=viewer).status_code == 200


def test_review_is_in_the_audit_log(client, resolved):
    client.put(f"/incidents/{resolved}/review", json=REVIEW)
    entries = client.get("/audit", headers=headers_for(client, Role.ADMIN)).json()
    [entry] = [e for e in entries if e["action"] == "incident.reviewed"]
    assert (entry["target"], entry["details"]) == (str(resolved), {"cause": "change"})
