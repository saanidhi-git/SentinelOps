"""Classify an incident and choose which specialists should look at it."""

from typing import Literal

from core.resilience.fallback_classifier import IncidentCategory
from core.resilience.resilient_llm_client import ResilientLLMClient
from db.models import Severity
from pydantic import BaseModel

from agents._base.report import IncidentContext

Specialist = Literal["metrics", "logs", "deployment"]
EVERYONE: list[Specialist] = ["metrics", "logs", "deployment"]

# Categories that a change to the service rarely causes.
_WITHOUT_DEPLOYMENT = {IncidentCategory.NETWORK, IncidentCategory.DEPENDENCY}
_SURE_ENOUGH = 0.7


class InvestigationPlan(BaseModel):
    category: IncidentCategory
    confidence: float
    reason: str
    source: Literal["llm", "rules"]
    specialists: list[Specialist]


class RouterAgent:
    def __init__(self, llm: ResilientLLMClient) -> None:
        self._llm = llm

    async def plan(self, incident: IncidentContext) -> InvestigationPlan:
        result = await self._llm.classify_incident(incident.title, incident.summary)
        # A wrong guess could hide the cause, so skip a specialist only when the guess is
        # confident and the incident is not serious.
        may_skip = (
            result.category in _WITHOUT_DEPLOYMENT
            and result.confidence >= _SURE_ENOUGH
            and incident.severity in (Severity.LOW, Severity.MEDIUM)
        )
        return InvestigationPlan(
            **result.model_dump(),
            specialists=["metrics", "logs"] if may_skip else EVERYONE,
        )
