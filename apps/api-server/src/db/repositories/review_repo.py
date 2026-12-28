"""Reads and writes for reviews. The caller decides when to commit."""

import uuid
from typing import Any

from core.exceptions import NotFoundError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.incident import Incident
from db.models.review import Review


class ReviewRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save(self, incident_id: uuid.UUID, **values: Any) -> Review:
        """Create or replace. Lock the incident first, or two people could collide."""
        review = await self.find(incident_id)
        if review is None:
            review = Review(incident_id=incident_id)
            self._session.add(review)
        for name, value in values.items():
            setattr(review, name, value)
        await self._session.flush()
        return review

    async def find(self, incident_id: uuid.UUID) -> Review | None:
        return await self._session.get(Review, incident_id)

    async def get(self, incident_id: uuid.UUID) -> Review:
        review = await self.find(incident_id)
        if review is None:
            raise NotFoundError(f"Incident {incident_id} has not been reviewed")
        return review

    async def count_findings(self) -> list[tuple[str, str | None, str, int]]:
        """How often each (verdict, suspected cause, real cause) occurred."""
        columns = (Review.verdict, Review.suspected_cause, Review.cause)
        query = (
            select(*columns, func.count()).where(Review.verdict.is_not(None)).group_by(*columns)
        )
        return [tuple(row) for row in await self._session.execute(query)]

    async def count_actions(self, service: str | None = None) -> list[tuple[str, bool, int]]:
        """How often each action helped and did not help, for one service or for all."""
        columns = (Review.action, Review.action_helped)
        query = (
            select(*columns, func.count())
            .where(Review.action.is_not(None), Review.action_helped.is_not(None))
            .group_by(*columns)
        )
        if service is not None:
            query = query.join(Incident).where(Incident.service == service)
        return [tuple(row) for row in await self._session.execute(query)]

    async def count_causes(self, service: str) -> list[tuple[str, int]]:
        """How often each cause was confirmed for a service, most frequent first."""
        query = (
            select(Review.cause, func.count())
            .join(Incident)
            .where(Incident.service == service)
            .group_by(Review.cause)
            .order_by(func.count().desc(), Review.cause)
        )
        return [tuple(row) for row in await self._session.execute(query)]

    async def newest_ids(self, limit: int) -> list[uuid.UUID]:
        query = select(Review.incident_id).order_by(Review.created_at.desc()).limit(limit)
        return [*await self._session.scalars(query)]

    async def with_incidents(
        self, incident_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, tuple[Incident, Review]]:
        query = select(Incident, Review).join(Review).where(Incident.id.in_(incident_ids))
        rows = await self._session.execute(query)
        return {incident.id: (incident, review) for incident, review in rows}
