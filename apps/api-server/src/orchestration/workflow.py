"""The investigation workflow: router, then specialists side by side, then synthesis."""

import operator
from collections.abc import Awaitable, Callable, Sequence
from typing import Annotated, Any, TypedDict

import structlog
from agents._base.report import Agent, AgentReport, IncidentContext, Quality
from agents.router_agent.agent import InvestigationPlan, RouterAgent
from agents.synthesis_agent import SynthesisAgent
from langgraph.graph import END, START, StateGraph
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
        self, router: RouterAgent, specialists: Sequence[Agent], synthesis: SynthesisAgent
    ) -> None:
        self._router = router
        self._specialists = {agent.name: agent for agent in specialists}
        self._synthesis = synthesis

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

        graph.add_edge(START, "router")
        graph.add_conditional_edges("router", self._chosen, list(self._specialists))
        graph.add_edge("synthesis", END)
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
