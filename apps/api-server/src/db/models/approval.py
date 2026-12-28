import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from db.models.base import Base, UTCDateTime, text_enum, utc_now


class ApprovalStatus(StrEnum):
    PENDING = "pending"
    WITHDRAWN = "withdrawn"  # the incident moved on before anyone decided
    REJECTED = "rejected"
    # Approved, and then:
    MANUAL = "manual"  # a person has to carry it out
    SENDING = "sending"
    ACCEPTED = "accepted"  # the receiver took the request, which does not prove it worked
    FAILED = "failed"  # certainly not carried out
    UNKNOWN = "unknown"  # it may or may not have been carried out


class Approval(Base):
    """A question to a person: may one of these actions be carried out?"""

    __tablename__ = "approvals"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("investigations.id"), unique=True
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id"), index=True)
    # A copy, so that exactly what the person saw is what gets carried out.
    options: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    status: Mapped[ApprovalStatus] = mapped_column(
        text_enum(ApprovalStatus), default=ApprovalStatus.PENDING, index=True
    )
    chosen_option: Mapped[int | None]
    decided_by: Mapped[uuid.UUID | None]
    note: Mapped[str] = mapped_column(String(500), default="")
    outcome: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    decided_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
