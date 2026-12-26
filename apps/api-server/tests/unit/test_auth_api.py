import pytest
from api_helpers import PASSWORD, add_user, headers_for, login, running_api
from core.security.permissions import Role
from db.models import User
from sqlalchemy import update


@pytest.fixture
def client(database_url):
    with running_api(database_url) as test_client:
        yield test_client


def test_login_gives_a_working_token(client):
    headers = headers_for(client, Role.VIEWER)
    me = client.get("/auth/me", headers=headers)
    assert me.status_code == 200
    assert (me.json()["username"], me.json()["role"]) == ("viewer", "viewer")
    assert "password" not in me.text


def test_wrong_password_and_unknown_user_look_the_same(client):
    add_user(client, Role.VIEWER)
    wrong, unknown = login(client, "viewer", "wrong"), login(client, "nobody")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_disabled_user_cannot_log_in(client):
    add_user(client, Role.VIEWER, is_active=False)
    assert login(client, "viewer").status_code == 401


def test_disabling_a_user_ends_their_session(client):
    headers = headers_for(client, Role.VIEWER)

    async def disable():
        async with client.app.state.session_factory() as session:
            await session.execute(update(User).values(is_active=False))
            await session.commit()

    client.portal.call(disable)
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_missing_token_is_rejected(client):
    response = client.get("/auth/me")
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_only_admin_can_create_users_and_read_audit(client):
    new_user = {"username": "asha", "password": PASSWORD, "role": "operator"}
    operator, admin = headers_for(client, Role.OPERATOR), headers_for(client, Role.ADMIN)

    assert client.post("/auth/users", json=new_user, headers=operator).status_code == 403
    assert client.get("/audit", headers=operator).status_code == 403

    assert client.post("/auth/users", json=new_user, headers=admin).status_code == 201
    assert client.post("/auth/users", json=new_user, headers=admin).status_code == 409
    assert login(client, "asha").status_code == 200
    login(client, "asha", "wrong-password")

    entries = client.get("/audit", headers=admin)
    actions = [entry["action"] for entry in entries.json()]
    assert actions[:3] == ["login.failed", "login.succeeded", "user.created"]
    assert PASSWORD not in entries.text


def test_short_password_is_refused_without_echoing_it(client):
    body = {"username": "asha", "password": "short-pw", "role": "viewer"}
    response = client.post("/auth/users", json=body, headers=headers_for(client, Role.ADMIN))
    assert response.status_code == 422
    assert "short-pw" not in response.text


def test_login_attempts_are_limited(database_url):
    with running_api(database_url, login_rate_limit=2) as client:
        assert [login(client, "nobody").status_code for _ in range(3)] == [401, 401, 429]


def test_api_is_limited_but_health_is_not(database_url):
    with running_api(database_url, api_rate_limit=1) as client:
        assert client.get("/auth/me").status_code == 401
        assert client.get("/auth/me").status_code == 429
        assert client.get("/health").status_code == 200
