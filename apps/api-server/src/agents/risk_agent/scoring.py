"""Score how much could go wrong when an action is carried out."""

from enum import StrEnum

from pydantic import BaseModel

from agents.remediation_agent.playbook import Action, ActionKind
from agents.risk_agent.topology import Topology


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Risk(BaseModel):
    level: RiskLevel
    score: float
    reasons: list[str]
    affected_services: list[str]


# Chosen by judgment, not learned from past incidents.
_BASE = {ActionKind.SCALE_OUT: 0.1, ActionKind.RESTART: 0.2, ActionKind.ROLLBACK: 0.25}
_MEDIUM, _HIGH = 0.3, 0.6


def score_risk(
    action: Action, *, confidence: float, risky_changes: list[str], topology: Topology
) -> Risk:
    """Only for actions that a system carries out, not for manual steps."""
    name = action.parameters["service"]
    score = _BASE[action.kind]
    reasons = []

    service = topology.services.get(name)
    affected = topology.dependents_of(name)
    if service is None:
        score += 0.15
        reasons.append(f"{name} is not in the topology file, so its importance is unknown")
    elif service.critical:
        score += 0.1
        reasons.append(f"{name} is critical")
    if affected:
        score += min(0.05 * len(affected), 0.2)
        reasons.append(f"Other services depend on it: {', '.join(affected)}")
    if confidence < 0.7:
        score += 0.15
        reasons.append("The root cause is uncertain")
    if action.kind is ActionKind.ROLLBACK and "database migration" in risky_changes:
        score += 0.4
        reasons.append("The deployment changed the database, so old code may not fit the new data")

    score = round(min(score, 1), 2)
    level = (
        RiskLevel.HIGH
        if score >= _HIGH
        else RiskLevel.MEDIUM
        if score >= _MEDIUM
        else RiskLevel.LOW
    )
    return Risk(level=level, score=score, reasons=reasons, affected_services=affected)
