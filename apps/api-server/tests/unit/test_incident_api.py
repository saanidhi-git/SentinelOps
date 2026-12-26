import uuid

import pytest
from api_helpers import headers_for, running_api
from core.security.permissions import Role

ALERT = {
    "title": "High error rate on payment-api",
    "source": "prometheus",
    "service": "payment-api",
    "severity": "critical",
}


@pytest.fixture
def anonymous(database_url):
    with running_api(database_url) as client:
        yield client


@pytest.fixture
def client(anonymous):
    """Signed in as an operator."""
    anonymous.headers.update(headers_for(anonymous, Role.OPERATOR))
    return anonymous


def test_health_needs_no_login(anonymous):
    assert anonymous.get("/health").json() == {"status": "ok"}
    assert anonymous.get("/health/ready").json() == {"status": "ok", "database": "up"}


def test_incidents_need_a_login(anonymous):
    path = f"/incidents/{uuid.uuid4()}"
    responses = [
        anonymous.get("/incidents"),
        anonymous.get(path),
        anonymous.post("/incidents/webhook", json=ALERT),
        anonymous.patch(f"{path}/status", json={"status": "resolved"}),
    ]
    assert [r.status_code for r in responses] == [401] * 4


def test_roles_limit_what_users_can_do(anonymous):
    viewer, service = headers_for(anonymous, Role.VIEWER), headers_for(anonymous, Role.SERVICE)
    assert anonymous.post("/incidents/webhook", json=ALERT, headers=viewer).status_code == 403
    created = anonymous.post("/incidents/webhook", json=ALERT, headers=service)
    assert created.status_code == 201
    assert anonymous.get("/incidents", headers=service).status_code == 403
    assert len(anonymous.get("/incidents", headers=viewer).json()) == 1

    status_path = f"/incidents/{created.json()['id']}/status"
    change = anonymous.patch(status_path, json={"status": "resolved"}, headers=viewer)
    assert change.status_code == 403


def test_alert_becomes_a_readable_incident(client):
    created = client.post("/incidents/webhook", json=ALERT)
    assert created.status_code == 201
    incident = created.json()
    assert incident["status"] == "open"

    assert client.get(f"/incidents/{incident['id']}").json() == incident
    assert [i["id"] for i in client.get("/incidents").json()] == [incident["id"]]
    assert client.get("/incidents", params={"status": "resolved"}).json() == []


def test_status_change_follows_the_rules(client):
    incident_id = client.post("/incidents/webhook", json=ALERT).json()["id"]
    path = f"/incidents/{incident_id}/status"
    assert client.patch(path, json={"status": "resolved"}).json()["status"] == "resolved"
    assert client.patch(path, json={"status": "investigating"}).status_code == 409


@pytest.mark.parametrize("change", [{"severity": "huge"}, {"title": "   "}])
def test_bad_alert_is_rejected(client, change):
    assert client.post("/incidents/webhook", json=ALERT | change).status_code == 422
    assert client.get("/incidents").json() == []


def test_unknown_incident_returns_404(client):
    response = client.get(f"/incidents/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
