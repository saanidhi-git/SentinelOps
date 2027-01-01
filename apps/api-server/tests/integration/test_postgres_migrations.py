"""PostgreSQL has its own types, so the migrations are compared there as well."""

import asyncio
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from core.config import get_settings
from db.models import Base
from db.session import create_engine

INI = Path(__file__).resolve().parents[2] / "alembic.ini"


@pytest.fixture
def config(monkeypatch, postgres_url):
    async def remove_tables():
        engine = create_engine(postgres_url)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
        await engine.dispose()

    asyncio.run(remove_tables())
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    yield Config(INI)
    get_settings.cache_clear()


def test_migrations_match_the_models(config):
    command.upgrade(config, "head")
    command.check(config)
    command.downgrade(config, "base")
