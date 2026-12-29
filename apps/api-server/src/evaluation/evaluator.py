"""Measure how often investigations name the right cause of made-up incidents."""

import uuid
from collections import Counter, defaultdict
from datetime import UTC, datetime

import httpx
from agents._base.report import Evidence, IncidentContext
from agents._base.summarizer import Summarizer
from agents.deployment_agent.agent import DeploymentAgent
from agents.logs_agent.agent import LogsAgent
from agents.metrics_agent.agent import MetricsAgent
from agents.remediation_agent.agent import RemediationAgent
from agents.risk_agent.topology import Topology
from agents.rootcause_agent.agent import RootCause, RootCauseAgent, Verdict
from agents.router_agent.agent import RouterAgent
from agents.synthesis_agent import Synthesis, SynthesisAgent
from causality.effects import SYMPTOMS
from causality.signals import SignalKind, to_signal
from core.resilience.resilient_llm_client import ResilientLLMClient
from db.models import Severity
from memory.long_term.incident_memory import Recollection
from orchestration.workflow import InvestigationWorkflow
from pydantic import BaseModel
from simulation.monitoring import create_monitoring
from simulation.scenario import Scenario
from tools.github.client import GitHubClient
from tools.github.tools import github_tools
from tools.loki.client import LokiClient
from tools.loki.tools import loki_tools
from tools.prometheus.client import PrometheusClient
from tools.prometheus.tools import prometheus_tools
from tools.registry import ToolRegistry


class CaseResult(BaseModel):
    scenario: str
    expected: SignalKind | None
    found: SignalKind | None
    verdict: Verdict
    confidence: float
    # What someone would say who simply blames the newest deployment.
    simple_guess: SignalKind | None

    @property
    def correct(self) -> bool:
        return self.found == self.expected


class Evaluation(BaseModel):
    cases: list[CaseResult]

    @property
    def accuracy(self) -> float:
        return sum(case.correct for case in self.cases) / len(self.cases)

    @property
    def simple_accuracy(self) -> float:
        return sum(case.simple_guess == case.expected for case in self.cases) / len(self.cases)

    def by_verdict(self) -> dict[Verdict, tuple[int, int]]:
        """How many answers with each verdict were right, and how many there were."""
        counts: defaultdict[Verdict, Counter] = defaultdict(Counter)
        for case in self.cases:
            counts[case.verdict][case.correct] += 1
        return {verdict: (count[True], count.total()) for verdict, count in counts.items()}


class _NothingRemembered:
    async def recall(self, incident: IncidentContext, synthesis: Synthesis) -> Recollection:
        return Recollection()


def named_cause(root_cause: RootCause) -> SignalKind | None:
    if root_cause.cause is None or root_cause.verdict is Verdict.UNKNOWN:
        return None
    return root_cause.cause.kind


def simple_guess(evidence: list[Evidence]) -> SignalKind | None:
    """Blame the newest deployment, else the strongest thing that is not just a symptom."""
    kinds = [to_signal(item).kind for item in evidence]
    if SignalKind.CHANGE in kinds:
        return SignalKind.CHANGE
    return next((kind for kind in kinds if kind not in SYMPTOMS), None)


async def evaluate(scenarios: list[Scenario], llm: ResilientLLMClient) -> Evaluation:
    """Runs the real tools, agents and workflow. Only the monitoring systems are made up."""
    transport = httpx.ASGITransport(app=create_monitoring(scenarios))
    async with httpx.AsyncClient(transport=transport, base_url="http://simulation") as http:
        tools = ToolRegistry()
        tools.add(
            *prometheus_tools(PrometheusClient(http)),
            *loki_tools(LokiClient(http)),
            *github_tools(GitHubClient(http, "simulation")),
        )
        summarizer = Summarizer(llm)
        workflow = InvestigationWorkflow(
            RouterAgent(llm),
            [agent(tools, summarizer) for agent in (MetricsAgent, LogsAgent, DeploymentAgent)],
            SynthesisAgent(summarizer),
            RootCauseAgent(llm),
            RemediationAgent(Topology()),
            _NothingRemembered(),
        )
        return Evaluation(cases=[await _investigate(workflow, item) for item in scenarios])


async def _investigate(workflow: InvestigationWorkflow, scenario: Scenario) -> CaseResult:
    incident = IncidentContext(
        id=uuid.uuid4(),
        title=scenario.title,
        summary="",
        service=scenario.service,
        severity=Severity.HIGH,
        created_at=datetime.now(UTC),
    )

    async def save_nothing(name: str, output: dict) -> None:
        pass

    outputs = await workflow.run(incident, {}, save_nothing)
    root_cause = RootCause.model_validate(outputs["root_cause"])
    evidence = Synthesis.model_validate(outputs["synthesis"]).evidence
    return CaseResult(
        scenario=scenario.name,
        expected=scenario.cause,
        found=named_cause(root_cause),
        verdict=root_cause.verdict,
        confidence=root_cause.confidence,
        simple_guess=simple_guess(evidence),
    )
