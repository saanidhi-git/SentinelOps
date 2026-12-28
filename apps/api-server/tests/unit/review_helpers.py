"""Finished investigations with a chosen root cause, for review tests."""

import uuid
from datetime import timedelta

from agent_helpers import NO_LLM, make_incident
from agents._base.report import Evidence, Quality
from agents.remediation_agent.agent import RemediationAgent
from agents.risk_agent.topology import Topology
from agents.rootcause_agent.agent import RootCause, RootCauseAgent
from agents.synthesis_agent import Synthesis
from core.resilience.fallback_classifier import IncidentCategory
from db.models import IncidentStatus
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from orchestration.runner import finish
from orchestration.start import queue_investigation
from signal_helpers import deployment, metric

BAD_DEPLOYMENT = (deployment(before=12), metric("error_rate"))


async def steps_for(*evidence: Evidence) -> dict[str, dict]:
    """What the real agents conclude from this evidence."""
    incident = make_incident()
    synthesis = Synthesis(
        category=IncidentCategory.UNKNOWN,
        quality=Quality.GOOD,
        summary="Something is wrong.",
        evidence=list(evidence),
        problems=[],
    )
    root_cause: RootCause = await RootCauseAgent(NO_LLM).analyze(incident, synthesis)
    plan = RemediationAgent(Topology()).propose(incident, synthesis, root_cause)
    steps = {"synthesis": synthesis, "root_cause": root_cause, "remediation": plan}
    return {name: step.model_dump(mode="json") for name, step in steps.items()}


async def add_incident(sessions, **fields) -> uuid.UUID:
    values = {
        "title": "Payments fail",
        "source": "test",
        "service": "payment-api",
        "severity": "high",
    }
    async with sessions() as session:
        incident = await IncidentRepository(session).create(**(values | fields))
        await session.commit()
        return incident.id


async def investigate(sessions, incident_id: uuid.UUID, *evidence: Evidence) -> None:
    async with sessions() as session:
        investigation = await queue_investigation(
            session, incident_id, uuid.uuid4(), timedelta(minutes=5)
        )
        for name, output in (await steps_for(*evidence)).items():
            await InvestigationRepository(session).save_step(investigation.id, name, output)
        await session.commit()
    await finish(sessions, investigation.id, None)


async def resolve(sessions, incident_id: uuid.UUID) -> None:
    async with sessions() as session:
        await IncidentRepository(session).change_status(incident_id, IncidentStatus.RESOLVED)
        await session.commit()
