from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from core.config import get_settings

INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@pytest.fixture
def config(monkeypatch, database_url):
    """Not used from async tests: the migrations start their own event loop."""
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()
    yield Config(INI)
    get_settings.cache_clear()


def test_migrations_create_exactly_the_tables_of_the_models(config):
    """If this fails, a model changed. See docs/deployment.md for adding a migration."""
    command.upgrade(config, "head")
    command.check(config)


def test_migrations_can_be_undone(config):
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    command.upgrade(config, "head")
