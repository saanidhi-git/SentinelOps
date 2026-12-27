from datetime import timedelta

import pytest
from core.exceptions import ConflictError
from db.models import InvestigationStatus, Severity
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository

LEASE, EXPIRED = timedelta(minutes=5), timedelta(seconds=-1)


@pytest.fixture
async def incident_id(session):
    incident = await IncidentRepository(session).create(
        title="x", source="test", service="api", severity=Severity.LOW
    )
    return incident.id


@pytest.fixture
def repo(session):
    return InvestigationRepository(session)


async def test_one_unfinished_investigation_per_incident(repo, incident_id):
    first = await repo.queue(incident_id, LEASE)
    with pytest.raises(ConflictError):
        await repo.queue(incident_id, LEASE)
    await repo.finish(first.id)
    assert (await repo.queue(incident_id, LEASE)).id != first.id
    assert len(await repo.list_for(incident_id)) == 2


async def test_only_one_worker_can_claim(repo, incident_id):
    investigation = await repo.queue(incident_id, LEASE)
    assert await repo.claim(investigation.id, LEASE)
    assert not await repo.claim(investigation.id, LEASE)


async def test_abandoned_investigation_can_be_continued(repo, incident_id):
    investigation = await repo.queue(incident_id, LEASE)
    await repo.claim(investigation.id, EXPIRED)
    await repo.save_step(investigation.id, "router", {"a": 1})

    again = await repo.queue(incident_id, LEASE)
    assert again.id == investigation.id
    assert again.status is InvestigationStatus.QUEUED
    assert await repo.steps(again.id) == {"router": {"a": 1}}


async def test_finished_investigation_cannot_be_claimed_or_changed(repo, session, incident_id):
    investigation = await repo.queue(incident_id, LEASE)
    await repo.finish(investigation.id, error="Took too long")
    await repo.finish(investigation.id)
    assert not await repo.claim(investigation.id, LEASE)
    await session.refresh(investigation)
    assert (investigation.status, investigation.error) == (
        InvestigationStatus.FAILED,
        "Took too long",
    )
