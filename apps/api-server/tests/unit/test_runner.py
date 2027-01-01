import asyncio
import uuid

import pytest
from db.models import Base, IncidentStatus, InvestigationStatus, Severity
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from db.session import create_engine, create_session_factory
from orchestration.runner import InvestigationRunner, lease_for
from orchestration.start import queue_investigation
from workflow_helpers import fake_agents, workflow_of


@pytest.fixture
async def sessions(database_url):
    engine = create_engine(database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield create_session_factory(engine)
    await engine.dispose()


@pytest.fixture
async def queued(sessions):
    async with sessions() as session:
        incident = await IncidentRepository(session).create(
            title="x", source="test", service="api", severity=Severity.HIGH
        )
        investigation = await queue_investigation(
            session, incident.id, uuid.uuid4(), lease_for(60)
        )
        await session.commit()
        return investigation


async def result(sessions, investigation):
    async with sessions() as session:
        repo = InvestigationRepository(session)
        saved = await repo.get(investigation.id)
        incident = await IncidentRepository(session).get(investigation.incident_id)
        return saved, incident.status, await repo.steps(investigation.id)


async def test_finished_investigation_is_stored(sessions, queued):
    await InvestigationRunner(sessions, workflow_of(fake_agents()), 60).run(queued.id)
    saved, incident_status, steps = await result(sessions, queued)
    assert (saved.status, saved.error) == (InvestigationStatus.COMPLETED, None)
    assert saved.finished_at is not None
    # The fake deployment is blamed, and rolling it back needs a person's approval.
    assert incident_status is IncidentStatus.AWAITING_APPROVAL
    assert set(steps) == {
        "router",
        "metrics",
        "logs",
        "deployment",
        "synthesis",
        "memory",
        "root_cause",
        "remediation",
    }


async def test_second_delivery_does_nothing(sessions, queued):
    agents = fake_agents()
    runner = InvestigationRunner(sessions, workflow_of(agents), 60)
    await runner.run(queued.id)
    await runner.run(queued.id)
    assert [agent.runs for agent in agents] == [1, 1, 1]


async def test_slow_investigation_fails_with_a_reason(sessions, queued):
    class Slow:
        async def run(self, *args):
            await asyncio.sleep(60)

    await InvestigationRunner(sessions, Slow(), 0.05).run(queued.id)
    saved, incident_status, _ = await result(sessions, queued)
    assert (saved.status, saved.error) == (
        InvestigationStatus.FAILED,
        "Took longer than 0.05 seconds",
    )
    assert incident_status is IncidentStatus.FAILED


async def test_failure_does_not_reopen_a_resolved_incident(sessions, queued):
    class ResolvedMeanwhile:
        async def run(self, *args):
            async with sessions() as session:
                repo = IncidentRepository(session)
                await repo.change_status(queued.incident_id, IncidentStatus.RESOLVED)
                await session.commit()
            raise RuntimeError("bug")

    await InvestigationRunner(sessions, ResolvedMeanwhile(), 60).run(queued.id)
    saved, incident_status, _ = await result(sessions, queued)
    assert saved.status is InvestigationStatus.FAILED
    assert incident_status is IncidentStatus.RESOLVED


async def test_waiting_approval_is_announced_once(sessions, queued):
    announced = []

    async def notify(approval):
        announced.append(approval.options[0]["action"]["kind"])

    runner = InvestigationRunner(sessions, workflow_of(fake_agents()), 60, notify=notify)
    await runner.run(queued.id)
    await runner.run(queued.id)
    assert announced == ["rollback_deployment"]
