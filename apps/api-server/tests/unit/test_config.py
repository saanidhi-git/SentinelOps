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
