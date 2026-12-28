"""Integration tests use real servers. Without their URLs they are skipped."""

import asyncio
import os
import sys

import pytest
from db.models import Base
from db.session import create_engine, create_session_factory
from sqlalchemy import make_url

if sys.platform == "win32":
    # psycopg cannot use the default event loop on Windows.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def service_url(name: str) -> str:
    url = os.environ.get(name)
    if not url:
        pytest.skip(f"{name} is not set")
    return url


@pytest.fixture
def postgres_url() -> str:
    """A database with fresh, empty tables."""
    url = service_url("TEST_POSTGRES_URL")
    if not (make_url(url).database or "").endswith("_test"):
        pytest.fail("These tests delete all data, so the database name must end in _test")

    async def reset() -> None:
        engine = create_engine(url)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            await connection.run_sync(Base.metadata.create_all)
        await engine.dispose()

    asyncio.run(reset())
    return url


@pytest.fixture
async def sessions(postgres_url):
    engine = create_engine(postgres_url)
    yield create_session_factory(engine)
    await engine.dispose()


@pytest.fixture
def redis_url() -> str:
    return service_url("TEST_REDIS_URL")


@pytest.fixture
def qdrant_url() -> str:
    return service_url("TEST_QDRANT_URL")
