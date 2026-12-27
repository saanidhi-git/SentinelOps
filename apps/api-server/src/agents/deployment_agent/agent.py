"""Find deployments that happened before the incident."""

from datetime import UTC, datetime, timedelta

from tools.registry import ToolRegistry

from agents._base.report import AgentReport, Evidence, IncidentContext, Quality
from agents._base.summarizer import Summarizer
from agents.deployment_agent.risk import deployment_strength, risky_changes

_HOURS_BEFORE = 24
_MAX_TOOL_HOURS = 168


class DeploymentAgent:
    name = "deployment"

    def __init__(self, tools: ToolRegistry, summarizer: Summarizer) -> None:
        self._tools = tools
        self._summarizer = summarizer

    async def investigate(self, incident: IncidentContext) -> AgentReport:
        # The tool looks back from now, so an older incident needs a longer search.
        since_incident = datetime.now(UTC) - incident.created_at
        hours = _HOURS_BEFORE + max(0, int(since_incident / timedelta(hours=1)) + 1)
        result = await self._tools.execute(
            "get_recent_deployments",
            {"service": incident.service, "hours": min(hours, _MAX_TOOL_HOURS)},
        )
        if not result.ok:
            return AgentReport(
                agent=self.name,
                quality=Quality.MISSING,
                summary="Deployments could not be checked.",
                problems=[f"get_recent_deployments: {result.error}"],
            )
        report = AgentReport(
            agent=self.name,
            quality=Quality.GOOD,
            summary=f"No deployments in the {_HOURS_BEFORE} hours before the incident.",
        )
        for deployment in result.data["deployments"]:
            age = incident.created_at - datetime.fromisoformat(deployment["created_at"])
            if timedelta(0) <= age <= timedelta(hours=_HOURS_BEFORE):
                # Only the newest one is looked at in detail.
                await self._add(report, incident, deployment, age, detailed=not report.evidence)
        if report.evidence:
            report.summary, report.summary_source = await self._summarizer.summarize(
                incident, report.evidence
            )
        return report

    async def _add(
        self,
        report: AgentReport,
        incident: IncidentContext,
        deployment: dict,
        age: timedelta,
        *,
        detailed: bool,
    ) -> None:
        sha, state = deployment["sha"], deployment["state"]
        data, risky = dict(deployment), []
        text = (
            f"Commit {sha[:7]} was deployed to {deployment['environment']} "
            f"{_minutes(age)} before the incident ({state})"
        )
        if detailed:
            commit = await self._tools.execute(
                "get_commit_changes", {"service": incident.service, "sha": sha}
            )
            if commit.ok:
                paths = [file["path"] for file in commit.data["files"]]
                risky = risky_changes(paths)
                data |= {"message": commit.data["message"], "files": paths, "risky": risky}
                title = commit.data["message"].splitlines()[:1]
                text += f": {title[0][:100]}" if title else ""
                if risky:
                    text += f". It changed {', '.join(risky)}"
            else:
                report.quality = Quality.PARTIAL
                report.problems.append(f"get_commit_changes: {commit.error}")
        report.evidence.append(
            Evidence(
                id=f"deployment:{len(report.evidence) + 1}",
                summary=text + ".",
                strength=deployment_strength(age, state, len(risky)),
                data=data,
            )
        )


def _minutes(age: timedelta) -> str:
    minutes = round(age.total_seconds() / 60)
    return f"{minutes} minutes" if minutes < 120 else f"{minutes // 60} hours"
