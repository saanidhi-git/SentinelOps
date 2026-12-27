"""What agents receive and what they hand back."""

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Any, Literal, Protocol, Self

from db.models import Incident, Severity
from pydantic import BaseModel, Field
from tools.redact import redact


class IncidentContext(BaseModel):
    """The incident as agents see it, with secrets hidden."""

    id: uuid.UUID
    title: str
    summary: str
    service: str
    severity: Severity
    created_at: datetime

    @classmethod
    def from_incident(cls, incident: Incident) -> Self:
        return cls(
            id=incident.id,
            title=redact(incident.title),
            summary=redact(incident.summary),
            service=incident.service,
            severity=incident.severity,
            created_at=incident.created_at,
        )


class Evidence(BaseModel):
    id: str
    summary: str
    strength: float = Field(ge=0, le=1, description="How unusual or relevant this is")
    data: dict[str, Any] = Field(default_factory=dict)


class Quality(StrEnum):
    GOOD = "good"  # every source answered
    PARTIAL = "partial"  # some sources failed or had no data
    MISSING = "missing"  # nothing could be checked


class AgentReport(BaseModel):
    agent: str
    quality: Quality
    summary: str
    summary_source: Literal["llm", "rules"] = "rules"
    evidence: list[Evidence] = Field(default_factory=list)
    problems: list[str] = Field(default_factory=list)


def quality_of(checks: int, problems: int) -> Quality:
    if problems >= checks:
        return Quality.MISSING
    return Quality.PARTIAL if problems else Quality.GOOD


class Agent(Protocol):
    name: str

    async def investigate(self, incident: IncidentContext) -> AgentReport: ...
