"""Run one queued investigation and store what happened."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

import structlog
from agents._base.report import IncidentContext
from agents._base.summarizer import Summarizer
from agents.deployment_agent.agent import DeploymentAgent
from agents.logs_agent.agent import LogsAgent
from agents.metrics_agent.agent import MetricsAgent
from agents.remediation_agent.agent import RemediationAgent
from agents.risk_agent.topology import Topology
from agents.rootcause_agent.agent import RootCauseAgent
from agents.router_agent.agent import RouterAgent
from agents.synthesis_agent import SynthesisAgent
from core.config import Settings
from core.resilience.resilient_llm_client import open_llm
from db.models import Approval, IncidentStatus
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from memory.long_term.incident_memory import open_memory
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tools.factory import open_tools

from orchestration.approvals import request_approval
from orchestration.notifications import Notify, slack_notifier
from orchestration.workflow import InvestigationWorkflow

logger = structlog.get_logger(__name__)
_APPROVAL_LIFETIME = timedelta(minutes=30)


def lease_for(timeout_seconds: float) -> timedelta:
    """Longer than a run can take, so a live run never looks abandoned."""
    return timedelta(seconds=timeout_seconds + 60)


class InvestigationRunner:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        workflow: InvestigationWorkflow,
        timeout_seconds: float,
        approval_lifetime: timedelta = _APPROVAL_LIFETIME,
        notify: Notify | None = None,
    ) -> None:
        self._sessions = sessions
        self._workflow = workflow
        self._timeout = timeout_seconds
        self._approval_lifetime = approval_lifetime
        self._notify = notify

    async def run(self, investigation_id: uuid.UUID) -> None:
        async with self._sessions() as session:
            repo = InvestigationRepository(session)
            if not await repo.claim(investigation_id, lease_for(self._timeout)):
                logger.warning("investigation_not_claimed", id=str(investigation_id))
                return
            investigation = await repo.get(investigation_id)
            incident = await IncidentRepository(session).get(investigation.incident_id)
            context = IncidentContext.from_incident(incident)
            finished = await repo.steps(investigation_id)
            await session.commit()

        async def save_step(name: str, output: dict) -> None:
            # Steps run side by side, and a session cannot be shared between them.
            async with self._sessions() as session:
                await InvestigationRepository(session).save_step(investigation_id, name, output)
                await session.commit()

        error = None
        try:
            async with asyncio.timeout(self._timeout):
                await self._workflow.run(context, finished, save_step)
        except TimeoutError:
            error = f"Took longer than {self._timeout:g} seconds"
        except Exception:
            logger.exception("investigation_failed", id=str(investigation_id))
            error = "Unexpected failure, see the server log"
        approval = await finish(self._sessions, investigation_id, error, self._approval_lifetime)
        if approval and self._notify:
            await self._notify(approval)


async def finish(
    sessions: async_sessionmaker[AsyncSession],
    investigation_id: uuid.UUID,
    error: str | None,
    approval_lifetime: timedelta = _APPROVAL_LIFETIME,
) -> Approval | None:
    """Returns the approval that now waits for a person, if there is one."""
    approval = None
    async with sessions() as session:
        repo = InvestigationRepository(session)
        if not await repo.finish(investigation_id, error):
            return None
        investigation = await repo.get(investigation_id)
        if not error:
            approval = await request_approval(session, investigation, approval_lifetime)
        else:
            incidents = IncidentRepository(session)
            incident = await incidents.get(investigation.incident_id, for_update=True)
            # Someone may have resolved the incident in the meantime.
            if incident.status is IncidentStatus.INVESTIGATING:
                await incidents.change_status(incident.id, IncidentStatus.FAILED)
        await session.commit()
    logger.info("investigation_finished", id=str(investigation_id), error=error)
    return approval


@asynccontextmanager
async def open_runner(
    settings: Settings, sessions: async_sessionmaker[AsyncSession]
) -> AsyncIterator[InvestigationRunner]:
    """Connect the real tools and LLM providers, and disconnect afterwards."""
    topology = Topology.load(settings.topology_path)
    async with (
        open_tools(settings) as tools,
        open_llm(settings) as llm,
        open_memory(settings, sessions) as memory,
    ):
        summarizer = Summarizer(llm)
        workflow = InvestigationWorkflow(
            RouterAgent(llm),
            [agent(tools, summarizer) for agent in (MetricsAgent, LogsAgent, DeploymentAgent)],
            SynthesisAgent(summarizer),
            RootCauseAgent(llm),
            RemediationAgent(topology),
            memory,
        )
        yield InvestigationRunner(
            sessions,
            workflow,
            settings.investigation_timeout_seconds,
            timedelta(minutes=settings.approval_minutes),
            slack_notifier(tools, settings.dashboard_url),
        )
