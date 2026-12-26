"""Shared helpers for tests that call the real API."""

from contextlib import contextmanager
from unittest.mock import patch

from core.config import Settings
from core.security.passwords import hash_password
from core.security.permissions import Role
from db.models import User
from fastapi.testclient import TestClient
from main import create_app

PASSWORD = "unit-test-password"


@contextmanager
def running_api(database_url, **settings):
    app = create_app(
        Settings(_env_file=None, app_env="test", database_url=database_url, **settings)
    )
    # Real hashing is slow by design. test_passwords.py covers it at full strength.
    with patch("core.security.passwords._N", 16), TestClient(app) as client:
        yield client


def add_user(client, role: Role, **fields) -> str:
    """Create a user named after their role."""

    async def save():
        async with client.app.state.session_factory() as session:
            session.add(
                User(
                    username=role.value, password_hash=hash_password(PASSWORD), role=role, **fields
                )
            )
            await session.commit()

    client.portal.call(save)
    return role.value


def login(client, username: str, password: str = PASSWORD):
    return client.post("/auth/login", json={"username": username, "password": password})


def headers_for(client, role: Role) -> dict[str, str]:
    token = login(client, add_user(client, role)).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
