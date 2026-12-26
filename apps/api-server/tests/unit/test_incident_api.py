import uuid

import pytest
from core.config import Settings
from fastapi.testclient import TestClient
from main import create_app

ALERT = {
    "title": "High error rate on payment-api",
    "source": "prometheus",
    "service": "payment-api",
    "severity": "critical",
}


@pytest.fixture
def client(tmp_path):
    url = f"sqlite+aiosqlite:///{(tmp_path / 'api.db').as_posix()}"
    app = create_app(Settings(_env_file=None, app_env="test", database_url=url))
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_readiness(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/health/ready").json() == {"status": "ok", "database": "up"}


def test_alert_becomes_a_readable_incident(client):
    created = client.post("/incidents/webhook", json=ALERT)
    assert created.status_code == 201
    incident = created.json()
    assert incident["status"] == "open"

    fetched = client.get(f"/incidents/{incident['id']}").json()
    assert fetched == incident
    assert [i["id"] for i in client.get("/incidents").json()] == [incident["id"]]
    assert client.get("/incidents", params={"status": "resolved"}).json() == []


@pytest.mark.parametrize("change", [{"severity": "huge"}, {"title": "   "}])
def test_bad_alert_is_rejected(client, change):
    assert client.post("/incidents/webhook", json=ALERT | change).status_code == 422
    assert client.get("/incidents").json() == []


def test_unknown_incident_returns_404(client):
    response = client.get(f"/incidents/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
