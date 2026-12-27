"""Finished investigations whose fix waits for approval."""

import uuid
from datetime import timedelta

from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from orchestration.runner import finish
from orchestration.start import queue_investigation


def suggestion(kind="restart_service", level="medium") -> dict:
    return {
        "action": {
            "kind": kind,
            "title": kind,
            "reason": "test",
            "parameters": {} if kind == "manual" else {"service": "payment-api"},
        },
        "risk": None
        if kind == "manual"
        else {"level": level, "score": 0.5, "reasons": [], "affected_services": []},
    }


async def finish_with(
    sessions, incident_id: uuid.UUID, *options: dict, lifetime: timedelta = timedelta(hours=1)
) -> None:
    """Investigate the incident with exactly these suggestions as the result."""
    async with sessions() as session:
        investigation = await queue_investigation(
            session, incident_id, uuid.uuid4(), timedelta(minutes=5)
        )
        repo = InvestigationRepository(session)
        await repo.save_step(investigation.id, "remediation", {"options": list(options)})
        await session.commit()
    await finish(sessions, investigation.id, None, lifetime)


async def new_incident(sessions) -> uuid.UUID:
    async with sessions() as session:
        incident = await IncidentRepository(session).create(
            title="x", source="test", service="payment-api", severity="high"
        )
        await session.commit()
        return incident.id
