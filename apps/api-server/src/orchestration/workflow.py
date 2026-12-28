"""The investigation workflow.

Router, then specialists side by side, then synthesis, root cause and suggested fixes.
Similar past incidents are looked up at the same time as the root cause.
"""

import operator
from collections.abc import Awaitable, Callable, Sequence
from typing import Annotated, Any, TypedDict

import structlog
from agents._base.report import Agent, AgentReport, IncidentContext, Quality
from agents.remediation_agent.agent import RemediationAgent
from agents.rootcause_agent.agent import RootCause, RootCauseAgent
from agents.router_agent.agent import InvestigationPlan, RouterAgent
from agents.synthesis_agent import Synthesis, SynthesisAgent
from langgraph.graph import END, START, StateGraph
from memory.long_term.incident_memory import IncidentMemory
from pydantic import BaseModel

logger = structlog.get_logger(__name__)

Outputs = dict[str, dict[str, Any]]
SaveStep = Callable[[str, dict[str, Any]], Awaitable[None]]


class WorkflowState(TypedDict):
    incident: IncidentContext
    # Results by step name. Steps that run side by side each add their own.
    outputs: Annotated[Outputs, operator.or_]


class InvestigationWorkflow:
    def __init__(
        self,
        router: RouterAgent,
        specialists: Sequence[Agent],
        synthesis: SynthesisAgent,
        root_cause: RootCauseAgent,
        remediation: RemediationAgent,
        memory: IncidentMemory,
    ) -> None:
        self._router = router
        self._specialists = {agent.name: agent for agent in specialists}
        self._synthesis = synthesis
        self._root_cause = root_cause
        self._remediation = remediation
        self._memory = memory

    async def run(
        self, incident: IncidentContext, finished: Outputs, save_step: SaveStep
    ) -> Outputs:
        """Run every step that is not in `finished`, saving each one as soon as it is done."""
        graph = StateGraph(WorkflowState)

        def add_step(name: str, work: Callable[[WorkflowState], Awaitable[BaseModel]]) -> None:
            async def node(state: WorkflowState) -> dict[str, Outputs]:
                if name in state["outputs"]:
                    return {"outputs": {}}
                output = (await work(state)).model_dump(mode="json")
                await save_step(name, output)
                logger.info("step_finished", step=name, incident_id=str(incident.id))
                return {"outputs": {name: output}}

            graph.add_node(name, node)

        add_step("router", self._plan)
        for name, agent in self._specialists.items():
            add_step(name, self._specialist_work(agent))
            graph.add_edge(name, "synthesis")
        add_step("synthesis", self._combine)
        add_step("memory", self._recall)
        add_step("root_cause", self._analyze)
        add_step("remediation", self._propose)

        graph.add_edge(START, "router")
        graph.add_conditional_edges("router", self._chosen, list(self._specialists))
        # Past incidents are shown to people, but do not influence what is concluded today.
        graph.add_edge("synthesis", "memory")
        graph.add_edge("memory", END)
        graph.add_edge("synthesis", "root_cause")
        graph.add_edge("root_cause", "remediation")
        graph.add_edge("remediation", END)
        state = await graph.compile().ainvoke({"incident": incident, "outputs": finished})
        return state["outputs"]

    def _chosen(self, state: WorkflowState) -> list[str]:
        return InvestigationPlan.model_validate(state["outputs"]["router"]).specialists

    async def _plan(self, state: WorkflowState) -> InvestigationPlan:
        return await self._router.plan(state["incident"])

    @staticmethod
    def _specialist_work(agent: Agent) -> Callable[[WorkflowState], Awaitable[AgentReport]]:
        async def work(state: WorkflowState) -> AgentReport:
            try:
                return await agent.investigate(state["incident"])
            except Exception:
                # The other specialists' findings are still useful.
                logger.exception("agent_crashed", agent=agent.name)
                return AgentReport(
                    agent=agent.name,
                    quality=Quality.MISSING,
                    summary="This check failed unexpectedly.",
                    problems=["agent crashed"],
                )

        return work

    async def _combine(self, state: WorkflowState) -> BaseModel:
        outputs = state["outputs"]
        plan = InvestigationPlan.model_validate(outputs["router"])
        reports = [AgentReport.model_validate(outputs[name]) for name in plan.specialists]
        return await self._synthesis.combine(state["incident"], plan, reports)

    async def _recall(self, state: WorkflowState) -> BaseModel:
        synthesis = Synthesis.model_validate(state["outputs"]["synthesis"])
        return await self._memory.recall(state["incident"], synthesis)

    async def _analyze(self, state: WorkflowState) -> BaseModel:
        synthesis = Synthesis.model_validate(state["outputs"]["synthesis"])
        return await self._root_cause.analyze(state["incident"], synthesis)

    async def _propose(self, state: WorkflowState) -> BaseModel:
        outputs = state["outputs"]
        return self._remediation.propose(
            state["incident"],
            Synthesis.model_validate(outputs["synthesis"]),
            RootCause.model_validate(outputs["root_cause"]),
        )
