"""A real workflow with fake specialists."""

from agent_helpers import NO_LLM
from agents._base.report import AgentReport, Quality
from agents._base.summarizer import Summarizer
from agents.remediation_agent.agent import RemediationAgent
from agents.risk_agent.topology import Topology
from agents.rootcause_agent.agent import RootCauseAgent
from agents.router_agent.agent import RouterAgent
from agents.synthesis_agent import SynthesisAgent
from memory.long_term.incident_memory import Recollection
from orchestration.workflow import InvestigationWorkflow
from signal_helpers import deployment, log, metric

FOUND = {
    "metrics": metric("error_rate"),
    "logs": log(1, "NullPointerException", before=10),
    "deployment": deployment(before=12),
}


class FakeAgent:
    def __init__(self, name: str, error: BaseException | None = None) -> None:
        self.name = name
        self.error = error
        self.runs = 0

    async def investigate(self, incident) -> AgentReport:
        self.runs += 1
        if self.error:
            raise self.error
        return AgentReport(
            agent=self.name, quality=Quality.GOOD, summary="", evidence=[FOUND[self.name]]
        )


class NoMemory:
    async def recall(self, incident, synthesis) -> Recollection:
        return Recollection()


def fake_agents(**errors) -> list[FakeAgent]:
    return [FakeAgent(name, errors.get(name)) for name in ("metrics", "logs", "deployment")]


def workflow_of(agents, router=None, memory=None) -> InvestigationWorkflow:
    synthesis = SynthesisAgent(Summarizer(NO_LLM))
    return InvestigationWorkflow(
        router or RouterAgent(NO_LLM),
        agents,
        synthesis,
        RootCauseAgent(NO_LLM),
        RemediationAgent(Topology()),
        memory or NoMemory(),
    )
