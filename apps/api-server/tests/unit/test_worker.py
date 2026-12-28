import asyncio
import uuid

import pytest
from core.config import get_settings
from db.models import Base, InvestigationStatus, Severity
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from db.session import create_engine, create_session_factory
from orchestration.runner import lease_for
from orchestration.start import queue_investigation
from workers.tasks import run_investigation


@pytest.fixture
def environment(monkeypatch, database_url):
    for name, value in {
        "DATABASE_URL": database_url,
        "APP_ENV": "test",
        "PROMETHEUS_URL": "http://127.0.0.1:1",
        "LOKI_URL": "http://127.0.0.1:1",
        "TOOL_TIMEOUT_SECONDS": "0.2",
        "GITHUB_OWNER": "",
        "LLM_BASE_URL": "",
        "LLM_SECONDARY_BASE_URL": "",
        "LLM_LOCAL_BASE_URL": "",
        "QDRANT_URL": "",
        "EMBEDDING_BASE_URL": "",
    }.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_task_runs_a_queued_investigation(environment, database_url):
    """Not an async test: the task starts its own event loop, as it does in a worker."""

    async def with_session(work):
        engine = create_engine(database_url)
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with create_session_factory(engine)() as session:
            result = await work(session)
            await session.commit()
        await engine.dispose()
        return result

    async def queue(session):
        incident = await IncidentRepository(session).create(
            title="x", source="test", service="api", severity=Severity.LOW
        )
        return await queue_investigation(session, incident.id, uuid.uuid4(), lease_for(60))

    async def read(session):
        return await InvestigationRepository(session).get(queued.id)

    queued = asyncio.run(with_session(queue))
    run_investigation.apply(args=[str(queued.id)], throw=True)
    assert asyncio.run(with_session(read)).status is InvestigationStatus.COMPLETED
