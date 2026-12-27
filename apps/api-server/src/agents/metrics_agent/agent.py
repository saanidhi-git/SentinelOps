"""Check every health metric of the affected service."""

import asyncio

from tools.prometheus.tools import Metric
from tools.registry import ToolRegistry

from agents._base.report import AgentReport, IncidentContext, quality_of
from agents._base.summarizer import Summarizer
from agents.metrics_agent.rules import find_anomaly


class MetricsAgent:
    name = "metrics"

    def __init__(self, tools: ToolRegistry, summarizer: Summarizer) -> None:
        self._tools = tools
        self._summarizer = summarizer

    async def investigate(self, incident: IncidentContext) -> AgentReport:
        metrics = list(Metric)
        results = await asyncio.gather(
            *(
                self._tools.execute(
                    "get_service_metric", {"service": incident.service, "metric": metric}
                )
                for metric in metrics
            )
        )
        evidence, problems = [], []
        for metric, result in zip(metrics, results, strict=True):
            if not result.ok:
                problems.append(f"{metric}: {result.error}")
            elif not result.data["has_data"]:
                problems.append(f"{metric}: no data for this service")
            elif anomaly := find_anomaly(metric, result.data):
                evidence.append(anomaly)

        report = AgentReport(
            agent=self.name,
            quality=quality_of(len(metrics), len(problems)),
            summary="No unusual metrics found.",
            evidence=evidence,
            problems=problems,
        )
        if evidence:
            report.summary, report.summary_source = await self._summarizer.summarize(
                incident, evidence
            )
        elif len(problems) == len(metrics):
            report.summary = "Metrics could not be checked."
        return report
