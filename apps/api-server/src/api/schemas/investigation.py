import uuid
from datetime import datetime
from typing import Any

from db.models import InvestigationStatus
from pydantic import BaseModel, ConfigDict


class InvestigationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    status: InvestigationStatus
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class InvestigationDetail(InvestigationRead):
    # Results by step name: router, metrics, logs, deployment, synthesis, memory,
    # root_cause and remediation.
    steps: dict[str, dict[str, Any]]
