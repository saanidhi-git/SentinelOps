"""Reads and writes for incidents. The caller decides when to commit."""

import uuid

from core.exceptions import InvalidTransitionError, NotFoundError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.approval import Approval, ApprovalStatus
from db.models.incident import ALLOWED_TRANSITIONS, Incident, IncidentStatus, Severity


class IncidentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self, *, title: str, source: str, service: str, severity: Severity, summary: str = ""
    ) -> Incident:
        incident = Incident(
            title=title, source=source, service=service, severity=severity, summary=summary
        )
        self._session.add(incident)
        await self._session.flush()
        return incident

    async def get(self, incident_id: uuid.UUID, *, for_update: bool = False) -> Incident:
        incident = await self._session.get(Incident, incident_id, with_for_update=for_update)
        if incident is None:
            raise NotFoundError(f"Incident {incident_id} not found")
        return incident

    async def list(
        self, *, status: IncidentStatus | None = None, limit: int = 50, offset: int = 0
    ) -> list[Incident]:
        query = select(Incident).order_by(Incident.created_at.desc(), Incident.id)
        if status is not None:
            query = query.where(Incident.status == status)
        return [*await self._session.scalars(query.limit(limit).offset(offset))]

    async def change_status(self, incident_id: uuid.UUID, target: IncidentStatus) -> Incident:
        # Lock the row so two workers cannot both move the same incident.
        incident = await self.get(incident_id, for_update=True)
        if target not in ALLOWED_TRANSITIONS[incident.status]:
            raise InvalidTransitionError(f"Cannot move from {incident.status} to {target}")
        if incident.status is IncidentStatus.AWAITING_APPROVAL:
            # An undecided question about an incident that moved on must not be answered later.
            await self._session.execute(
                update(Approval)
                .where(
                    Approval.incident_id == incident_id, Approval.status == ApprovalStatus.PENDING
                )
                .values(status=ApprovalStatus.WITHDRAWN)
            )
        incident.status = target
        await self._session.flush()
        return incident
