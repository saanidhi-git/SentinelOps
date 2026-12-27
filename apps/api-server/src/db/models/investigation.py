import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from db.models.base import Base, UTCDateTime, text_enum, utc_now


class InvestigationStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


_UNFINISHED = text("status IN ('queued', 'running')")


class Investigation(Base):
    __tablename__ = "investigations"
    __table_args__ = (
        # The database itself refuses a second unfinished investigation of an incident.
        Index(
            "uq_unfinished_investigation",
            "incident_id",
            unique=True,
            postgresql_where=_UNFINISHED,
            sqlite_where=_UNFINISHED,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id"), index=True)
    status: Mapped[InvestigationStatus] = mapped_column(
        text_enum(InvestigationStatus), default=InvestigationStatus.QUEUED
    )
    # If this passes before the investigation finishes, whoever ran it has died.
    lease_until: Mapped[datetime] = mapped_column(UTCDateTime)
    error: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class InvestigationStep(Base):
    """The saved result of one finished step, so an interrupted run can continue."""

    __tablename__ = "investigation_steps"

    investigation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("investigations.id"), primary_key=True
    )
    name: Mapped[str] = mapped_column(String(50), primary_key=True)
    output: Mapped[dict[str, Any]] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
