"""Reads and writes for investigations. The caller decides when to commit."""

import uuid
from datetime import timedelta
from typing import Any

from core.exceptions import ConflictError, NotFoundError
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import Investigation, InvestigationStatus, InvestigationStep
from db.models.base import utc_now

_UNFINISHED = (InvestigationStatus.QUEUED, InvestigationStatus.RUNNING)


class InvestigationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def queue(self, incident_id: uuid.UUID, lease: timedelta) -> Investigation:
        """Create an investigation, or queue an abandoned one again so its steps are reused."""
        existing = await self._session.scalar(
            select(Investigation).where(
                Investigation.incident_id == incident_id, Investigation.status.in_(_UNFINISHED)
            )
        )
        if existing is not None:
            if existing.lease_until > utc_now():
                raise ConflictError("This incident is already being investigated")
            existing.status = InvestigationStatus.QUEUED
            existing.lease_until = utc_now() + lease
            await self._session.flush()
            return existing
        investigation = Investigation(incident_id=incident_id, lease_until=utc_now() + lease)
        try:
            async with self._session.begin_nested():
                self._session.add(investigation)
        except IntegrityError as exc:
            raise ConflictError("This incident is already being investigated") from exc
        return investigation

    async def claim(self, investigation_id: uuid.UUID, lease: timedelta) -> bool:
        """Take the investigation, unless someone else is working on it."""
        now = utc_now()
        result = await self._session.execute(
            update(Investigation)
            .where(
                Investigation.id == investigation_id,
                or_(
                    Investigation.status == InvestigationStatus.QUEUED,
                    and_(
                        Investigation.status == InvestigationStatus.RUNNING,
                        Investigation.lease_until <= now,
                    ),
                ),
            )
            .values(status=InvestigationStatus.RUNNING, lease_until=now + lease)
        )
        return result.rowcount == 1

    async def finish(self, investigation_id: uuid.UUID, error: str | None = None) -> bool:
        """False if it had already finished."""
        status = InvestigationStatus.FAILED if error else InvestigationStatus.COMPLETED
        result = await self._session.execute(
            update(Investigation)
            .where(Investigation.id == investigation_id, Investigation.status.in_(_UNFINISHED))
            .values(status=status, error=error, finished_at=utc_now())
        )
        return result.rowcount == 1

    async def get(self, investigation_id: uuid.UUID) -> Investigation:
        investigation = await self._session.get(Investigation, investigation_id)
        if investigation is None:
            raise NotFoundError(f"Investigation {investigation_id} not found")
        return investigation

    async def list_for(self, incident_id: uuid.UUID) -> list[Investigation]:
        query = (
            select(Investigation)
            .where(Investigation.incident_id == incident_id)
            .order_by(Investigation.created_at.desc())
        )
        return [*await self._session.scalars(query)]

    async def last_completed(self, incident_id: uuid.UUID) -> Investigation | None:
        query = (
            select(Investigation)
            .where(
                Investigation.incident_id == incident_id,
                Investigation.status == InvestigationStatus.COMPLETED,
            )
            .order_by(Investigation.finished_at.desc())
            .limit(1)
        )
        return await self._session.scalar(query)

    async def save_step(self, investigation_id: uuid.UUID, name: str, output: dict) -> None:
        self._session.add(
            InvestigationStep(investigation_id=investigation_id, name=name, output=output)
        )
        await self._session.flush()

    async def steps(self, investigation_id: uuid.UUID) -> dict[str, dict[str, Any]]:
        query = (
            select(InvestigationStep)
            .where(InvestigationStep.investigation_id == investigation_id)
            .order_by(InvestigationStep.created_at)
        )
        return {step.name: step.output for step in await self._session.scalars(query)}
