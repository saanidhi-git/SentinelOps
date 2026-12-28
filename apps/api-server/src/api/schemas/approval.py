import uuid
from datetime import datetime

from agents.remediation_agent.agent import Option
from db.models import ApprovalStatus
from pydantic import BaseModel, ConfigDict, Field


class ApprovalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    incident_id: uuid.UUID
    investigation_id: uuid.UUID
    options: list[Option]
    status: ApprovalStatus
    chosen_option: int | None
    decided_by: uuid.UUID | None
    note: str
    outcome: str | None
    created_at: datetime
    expires_at: datetime
    decided_at: datetime | None


class Rejection(BaseModel):
    note: str = Field(default="", max_length=500)


class Consent(Rejection):
    # Required on purpose: nobody should approve an action without naming it.
    option: int = Field(ge=0, description="Position in the list of options, starting at 0")
