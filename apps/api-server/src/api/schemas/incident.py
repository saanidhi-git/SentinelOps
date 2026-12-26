import uuid
from datetime import datetime
from typing import Annotated

from db.models import IncidentStatus, Severity
from pydantic import BaseModel, ConfigDict, StringConstraints


def _text(max_length: int):
    return Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)
    ]


class IncidentCreate(BaseModel):
    title: _text(300)
    source: _text(100)
    service: _text(200)
    severity: Severity
    summary: Annotated[str, StringConstraints(max_length=10_000)] = ""


class StatusChange(BaseModel):
    status: IncidentStatus


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    source: str
    service: str
    severity: Severity
    status: IncidentStatus
    summary: str
    created_at: datetime
    updated_at: datetime
