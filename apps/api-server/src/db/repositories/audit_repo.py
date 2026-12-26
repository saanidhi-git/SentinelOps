"""The audit trail. There is no update or delete on purpose."""

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import AuditLog


class AuditRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def record(
        self, action: str, *, actor_id: uuid.UUID | None, target: str = "", **details: Any
    ) -> None:
        """Add an entry to the caller's transaction, so it is saved with the change itself."""
        self._session.add(
            AuditLog(action=action, actor_id=actor_id, target=target, details=details)
        )
        await self._session.flush()

    async def list(self, *, limit: int = 50, offset: int = 0) -> list[AuditLog]:
        query = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id)
        return [*await self._session.scalars(query.limit(limit).offset(offset))]
