"""Reads and writes for approvals. The caller decides when to commit."""

import uuid
from datetime import timedelta
from typing import Any

from core.exceptions import ConflictError, NotFoundError
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from db.models.approval import Approval, ApprovalStatus
from db.models.base import utc_now


class ApprovalRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        investigation_id: uuid.UUID,
        incident_id: uuid.UUID,
        options: list[dict[str, Any]],
        lifetime: timedelta,
    ) -> Approval:
        approval = Approval(
            investigation_id=investigation_id,
            incident_id=incident_id,
            options=options,
            expires_at=utc_now() + lifetime,
        )
        self._session.add(approval)
        await self._session.flush()
        return approval

    async def get(self, approval_id: uuid.UUID) -> Approval:
        approval = await self._session.get(Approval, approval_id)
        if approval is None:
            raise NotFoundError(f"Approval {approval_id} not found")
        return approval

    async def list_open(self) -> list[Approval]:
        """Those that can still be decided, most urgent first."""
        query = (
            select(Approval)
            .where(Approval.status == ApprovalStatus.PENDING, Approval.expires_at > utc_now())
            .order_by(Approval.expires_at)
        )
        return [*await self._session.scalars(query)]

    async def list_for(self, incident_id: uuid.UUID) -> list[Approval]:
        query = (
            select(Approval)
            .where(Approval.incident_id == incident_id)
            .order_by(Approval.created_at.desc())
        )
        return [*await self._session.scalars(query)]

    async def last_carried_out(self, incident_id: uuid.UUID) -> Approval | None:
        """The last approved action, unless it certainly never happened."""
        query = (
            select(Approval)
            .where(
                Approval.incident_id == incident_id,
                Approval.chosen_option.is_not(None),
                Approval.status != ApprovalStatus.FAILED,
            )
            .order_by(Approval.decided_at.desc())
            .limit(1)
        )
        return await self._session.scalar(query)

    async def decide(
        self,
        approval: Approval,
        status: ApprovalStatus,
        *,
        user_id: uuid.UUID,
        note: str,
        option: int | None = None,
    ) -> None:
        """Only the first decision counts, even if two people click at the same moment."""
        now = utc_now()
        result = await self._session.execute(
            update(Approval)
            .where(
                Approval.id == approval.id,
                Approval.status == ApprovalStatus.PENDING,
                Approval.expires_at > now,
            )
            .values(
                status=status, chosen_option=option, decided_by=user_id, note=note, decided_at=now
            )
            .execution_options(synchronize_session=False)
        )
        await self._session.refresh(approval)
        if result.rowcount == 1:
            return
        if approval.status is ApprovalStatus.PENDING:
            raise ConflictError("This approval has expired. Start a new investigation")
        raise ConflictError(f"This approval is already {approval.status}")

    async def save_outcome(self, approval: Approval, status: ApprovalStatus, text: str) -> None:
        approval.status = status
        approval.outcome = text
        await self._session.flush()
