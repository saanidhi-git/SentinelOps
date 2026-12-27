"""Find the errors a service repeats most."""

from tools.registry import ToolRegistry

from agents._base.report import AgentReport, Evidence, IncidentContext, Quality
from agents._base.summarizer import Summarizer

_MAX_PATTERNS = 5


class LogsAgent:
    name = "logs"

    def __init__(self, tools: ToolRegistry, summarizer: Summarizer) -> None:
        self._tools = tools
        self._summarizer = summarizer

    async def investigate(self, incident: IncidentContext) -> AgentReport:
        result = await self._tools.execute(
            "search_logs", {"service": incident.service, "max_patterns": _MAX_PATTERNS}
        )
        if not result.ok:
            return AgentReport(
                agent=self.name,
                quality=Quality.MISSING,
                summary="Logs could not be checked.",
                problems=[f"search_logs: {result.error}"],
            )
        report = AgentReport(
            agent=self.name, quality=Quality.GOOD, summary="No error lines found in the logs."
        )
        if result.data["more_lines_exist"]:
            report.quality = Quality.PARTIAL
            report.problems.append("Only the newest matching lines were read")
        total = result.data["lines_found"]
        report.evidence = [
            Evidence(
                id=f"logs:{number}",
                summary=f"Logged {pattern['count']} times: {pattern['example'][:200]}",
                strength=_strength(pattern["count"], total),
                data=pattern,
            )
            for number, pattern in enumerate(result.data["patterns"], start=1)
        ]
        if report.evidence:
            report.summary, report.summary_source = await self._summarizer.summarize(
                incident, report.evidence
            )
        return report


def _strength(count: int, total: int) -> float:
    """An error matters more when it is frequent and dominates the others."""
    frequency = min(count, 50) / 50
    return round(0.2 + 0.3 * frequency + 0.4 * count / total, 2)
