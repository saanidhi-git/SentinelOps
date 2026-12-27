"""Combine the specialists' reports into one ranked picture."""

from typing import Literal

from core.resilience.fallback_classifier import IncidentCategory
from pydantic import BaseModel

from agents._base.report import AgentReport, Evidence, IncidentContext, Quality
from agents._base.summarizer import Summarizer
from agents.router_agent.agent import InvestigationPlan


class Synthesis(BaseModel):
    category: IncidentCategory
    quality: Quality
    summary: str
    summary_source: Literal["llm", "rules"] = "rules"
    evidence: list[Evidence]
    problems: list[str]


class SynthesisAgent:
    def __init__(self, summarizer: Summarizer) -> None:
        self._summarizer = summarizer

    async def combine(
        self, incident: IncidentContext, plan: InvestigationPlan, reports: list[AgentReport]
    ) -> Synthesis:
        evidence = sorted(
            (item for report in reports for item in report.evidence),
            key=lambda item: item.strength,
            reverse=True,
        )
        synthesis = Synthesis(
            category=plan.category,
            quality=_overall([report.quality for report in reports]),
            summary="No unusual signals were found.",
            evidence=evidence,
            problems=[f"{r.agent}: {problem}" for r in reports for problem in r.problems],
        )
        if evidence:
            synthesis.summary, synthesis.summary_source = await self._summarizer.summarize(
                incident, evidence
            )
        elif synthesis.quality is Quality.MISSING:
            synthesis.summary = "No source could be checked, so nothing is known yet."
        elif synthesis.quality is Quality.PARTIAL:
            synthesis.summary = "No unusual signals were found, but some checks failed."
        return synthesis


def _overall(qualities: list[Quality]) -> Quality:
    kinds = set(qualities)
    # One shared value means everyone agrees. Any mix is partial.
    return kinds.pop() if len(kinds) == 1 else Quality.PARTIAL
