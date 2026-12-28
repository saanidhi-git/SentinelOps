import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from db.models.base import Base, UTCDateTime, utc_now


class Review(Base):
    """What a person says really happened, written after the incident is over."""

    __tablename__ = "reviews"

    incident_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("incidents.id"), primary_key=True)
    cause: Mapped[str] = mapped_column(String(50))
    explanation: Mapped[str] = mapped_column(Text)
    # What the last investigation said, kept next to the truth so the two are easy to compare.
    verdict: Mapped[str | None] = mapped_column(String(20))
    suspected_cause: Mapped[str | None] = mapped_column(String(50))
    action: Mapped[str | None] = mapped_column(String(50))
    action_helped: Mapped[bool | None]
    reviewed_by: Mapped[uuid.UUID]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now, onupdate=utc_now)
