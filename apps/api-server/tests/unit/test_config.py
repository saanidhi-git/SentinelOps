import pytest
from core.config import Settings
from pydantic import ValidationError


def test_postgres_url_escapes_special_characters():
    settings = Settings(_env_file=None, database_url=None, postgres_password="p@ss/word")
    assert settings.sqlalchemy_url == (
        "postgresql+psycopg://sentinelops:p%40ss%2Fword@localhost:5432/sentinelops"
    )


def test_database_url_takes_priority():
    settings = Settings(_env_file=None, database_url="sqlite+aiosqlite:///x.db")
    assert settings.sqlalchemy_url == "sqlite+aiosqlite:///x.db"


def test_password_is_hidden_in_repr():
    assert "hunter2" not in repr(Settings(_env_file=None, postgres_password="hunter2"))


def test_invalid_port_is_rejected():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, postgres_port=70000)


@pytest.mark.parametrize("secret", ["", "too-short"])
def test_production_needs_a_strong_auth_secret(secret):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", auth_secret_key=secret)


def test_development_gets_a_random_auth_secret():
    first, second = [Settings(_env_file=None, auth_secret_key="") for _ in range(2)]
    assert len(first.auth_secret_key.get_secret_value()) >= 32
    assert first.auth_secret_key != second.auth_secret_key


def test_action_webhook_needs_a_web_address_and_a_strong_secret():
    url = "https://ops.test/actions"
    for wrong in ({"action_webhook_secret": "short"}, {"action_webhook_url": "ops.test"}):
        values = {"action_webhook_url": url, "action_webhook_secret": "x" * 32} | wrong
        with pytest.raises(ValidationError):
            Settings(_env_file=None, **values)
    assert Settings(_env_file=None, action_webhook_url=url, action_webhook_secret="x" * 32)
