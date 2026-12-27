"""Queue an investigation for an incident."""

import uuid
from datetime import timedelta

from db.models import IncidentStatus, Investigation
from db.repositories.audit_repo import AuditRepository
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from sqlalchemy.ext.asyncio import AsyncSession


async def queue_investigation(
    session: AsyncSession, incident_id: uuid.UUID, actor_id: uuid.UUID, lease: timedelta
) -> Investigation:
    """The caller commits, then dispatches."""
    incidents = IncidentRepository(session)
    incident = await incidents.get(incident_id, for_update=True)
    if incident.status is not IncidentStatus.INVESTIGATING:
        await incidents.change_status(incident_id, IncidentStatus.INVESTIGATING)
    investigation = await InvestigationRepository(session).queue(incident_id, lease)
    await AuditRepository(session).record(
        "investigation.started",
        actor_id=actor_id,
        target=str(incident_id),
        investigation=str(investigation.id),
    )
    return investigation
