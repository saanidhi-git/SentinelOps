"""Behavior that SQLite cannot prove, above all two connections acting at the same time."""

import asyncio
import uuid
from datetime import timedelta

import pytest
from core.exceptions import ConflictError, InvalidTransitionError
from core.security.permissions import Role
from db.models import IncidentStatus, Severity
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from db.repositories.user_repo import UserRepository
from orchestration.start import queue_investigation

LEASE = timedelta(minutes=5)


@pytest.fixture
async def incident_id(sessions):
    async with sessions() as session:
        incident = await IncidentRepository(session).create(
            title="x", source="test", service="api", severity=Severity.HIGH
        )
        await session.commit()
        return incident.id


async def test_times_keep_their_timezone(sessions, incident_id):
    async with sessions() as session:
        incident = await IncidentRepository(session).get(incident_id)
    assert incident.created_at.utcoffset() == timedelta(0)


async def test_simultaneous_starts_create_one_investigation(sessions, incident_id):
    async def start():
        async with sessions() as session:
            await queue_investigation(session, incident_id, uuid.uuid4(), LEASE)
            await session.commit()

    results = await asyncio.gather(*(start() for _ in range(5)), return_exceptions=True)
    assert sorted(type(result).__name__ for result in results) == ["ConflictError"] * 4 + [
        "NoneType"
    ]


async def test_simultaneous_workers_claim_once(sessions, incident_id):
    async with sessions() as session:
        investigation = await InvestigationRepository(session).queue(incident_id, LEASE)
        await session.commit()

    async def claim():
        async with sessions() as session:
            claimed = await InvestigationRepository(session).claim(investigation.id, LEASE)
            await session.commit()
            return claimed

    assert sorted(await asyncio.gather(*(claim() for _ in range(5)))) == [False] * 4 + [True]


async def test_second_status_change_waits_and_sees_the_first(sessions, incident_id):
    async def investigate():
        async with sessions() as session:
            repo = IncidentRepository(session)
            await repo.change_status(incident_id, IncidentStatus.INVESTIGATING)

    async with sessions() as session:
        await IncidentRepository(session).change_status(incident_id, IncidentStatus.RESOLVED)
        waiting = asyncio.create_task(investigate())
        await asyncio.sleep(0.3)
        assert not waiting.done()
        await session.commit()
    with pytest.raises(InvalidTransitionError):
        await waiting


async def test_duplicate_username_is_a_conflict(sessions):
    async with sessions() as session:
        repo = UserRepository(session)
        await repo.create(username="asha", password_hash="x", role=Role.VIEWER)
        with pytest.raises(ConflictError):
            await repo.create(username="ASHA", password_hash="x", role=Role.VIEWER)
        assert await repo.get_by_username("asha") is not None
