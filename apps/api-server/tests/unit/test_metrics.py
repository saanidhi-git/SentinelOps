import pytest
from api_helpers import headers_for, running_api
from approval_helpers import finish_with, new_incident, suggestion
from core.security.permissions import Role


@pytest.fixture
def client(database_url):
    with running_api(database_url) as test_client:
        yield test_client


def lines(client) -> list[str]:
    answer = client.get("/metrics")
    assert answer.status_code == 200
    return answer.text.splitlines()


def test_requests_are_counted_by_pattern(client):
    headers = headers_for(client, Role.VIEWER)
    for number in range(2):
        client.get(f"/incidents/00000000-0000-0000-0000-00000000000{number}", headers=headers)
    client.get("/does/not/exist")
    found = lines(client)
    assert (
        'http_requests_total{method="GET",path="/incidents/{incident_id}",status="404"} 2.0'
        in found
    )
    # Neither ids nor addresses that someone made up become metrics of their own.
    assert not any("00000000" in line or "/does/not" in line for line in found)
    assert any(line.startswith("http_request_duration_seconds_bucket") for line in found)


def test_waiting_decisions_are_counted(client):
    assert "sentinelops_approvals_waiting 0.0" in lines(client)

    async def investigated():
        sessions = client.app.state.session_factory
        await finish_with(sessions, await new_incident(sessions), suggestion())

    client.portal.call(investigated)
    found = lines(client)
    assert "sentinelops_approvals_waiting 1.0" in found
    assert 'sentinelops_incidents{status="awaiting_approval"} 1.0' in found


def test_crashes_are_counted(client):
    @client.app.get("/crash")
    async def crash():
        raise RuntimeError("bug")

    with pytest.raises(RuntimeError):
        client.get("/crash")
    assert 'http_requests_total{method="GET",path="/crash",status="500"} 1.0' in lines(client)
