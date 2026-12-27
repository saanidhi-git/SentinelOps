"""A real workflow with fake specialists."""

from agent_helpers import NO_LLM
from agents._base.report import AgentReport, Evidence, Quality
from agents._base.summarizer import Summarizer
from agents.router_agent.agent import RouterAgent
from agents.synthesis_agent import SynthesisAgent
from orchestration.workflow import InvestigationWorkflow


class FakeAgent:
    def __init__(self, name: str, error: BaseException | None = None) -> None:
        self.name = name
        self.error = error
        self.runs = 0

    async def investigate(self, incident) -> AgentReport:
        self.runs += 1
        if self.error:
            raise self.error
        evidence = Evidence(id=f"{self.name}:1", summary=f"{self.name} found it.", strength=0.5)
        return AgentReport(
            agent=self.name, quality=Quality.GOOD, summary="", evidence=[evidence]
        )


def fake_agents(**errors) -> list[FakeAgent]:
    return [FakeAgent(name, errors.get(name)) for name in ("metrics", "logs", "deployment")]


def workflow_of(agents, router=None) -> InvestigationWorkflow:
    synthesis = SynthesisAgent(Summarizer(NO_LLM))
    return InvestigationWorkflow(router or RouterAgent(NO_LLM), agents, synthesis)
