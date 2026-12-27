import uuid
from datetime import UTC, datetime

import pytest
from core.exceptions import InvalidTransitionError, NotFoundError
from db.models import Base, IncidentStatus, Severity
from db.repositories.incident_repo import IncidentRepository
from db.session import create_engine, create_session_factory


@pytest.fixture
async def repo(tmp_path):
    engine = create_engine(f"sqlite+aiosqlite:///{(tmp_path / 'test.db').as_posix()}")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with create_session_factory(engine)() as session:
        yield IncidentRepository(session)
    await engine.dispose()


async def add(repo, title="High error rate"):
    return await repo.create(
        title=title, source="prometheus", service="payment-api", severity=Severity.CRITICAL
    )


async def test_new_incident_is_open(repo):
    incident = await add(repo)
    assert (await repo.get(incident.id)).status is IncidentStatus.OPEN


async def test_missing_incident_raises(repo):
    with pytest.raises(NotFoundError):
        await repo.get(uuid.uuid4())


async def test_list_filters_and_returns_newest_first(repo):
    first, second, third = [await add(repo, title) for title in ("one", "two", "three")]
    # Set by hand, because a fast computer can create all three in the same clock tick.
    for minute, incident in enumerate((first, second, third)):
        incident.created_at = datetime(2026, 1, 1, 12, minute, tzinfo=UTC)
    await repo.change_status(second.id, IncidentStatus.INVESTIGATING)

    assert [i.id for i in await repo.list(status=IncidentStatus.OPEN)] == [third.id, first.id]
    assert [i.id for i in await repo.list(limit=1, offset=1)] == [second.id]


async def test_resolved_incident_cannot_be_reopened(repo):
    incident = await add(repo)
    await repo.change_status(incident.id, IncidentStatus.RESOLVED)
    with pytest.raises(InvalidTransitionError):
        await repo.change_status(incident.id, IncidentStatus.INVESTIGATING)
