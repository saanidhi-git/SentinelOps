from datetime import timedelta

from agent_helpers import NO_LLM, NOON, FakeTools, make_incident
from agents._base.report import Quality
from agents._base.summarizer import Summarizer
from agents.deployment_agent.agent import DeploymentAgent


def deployed(before: timedelta, sha="a" * 40):
    return {
        "sha": sha,
        "environment": "production",
        "created_at": (NOON - before).isoformat(),
        "state": "success",
    }


COMMIT = {
    "message": "Shrink connection pool\n\nDetails",
    "files": [{"path": "config/db.yaml"}, {"path": "src/db.py"}],
}


async def investigate(**answers):
    tools = FakeTools(**answers)
    report = await DeploymentAgent(tools, Summarizer(NO_LLM)).investigate(make_incident())
    return report, tools


async def test_deployments_before_the_incident_become_evidence():
    deployments = [
        deployed(-timedelta(minutes=5)),  # after the incident
        deployed(timedelta(minutes=12)),
        deployed(timedelta(hours=5), sha="b" * 40),
        deployed(timedelta(hours=30)),  # too old
    ]
    report, tools = await investigate(
        get_recent_deployments={"deployments": deployments}, get_commit_changes=COMMIT
    )
    newest, older = report.evidence
    assert newest.summary == (
        "Commit aaaaaaa was deployed to production 12 minutes before the incident (success): "
        "Shrink connection pool. It changed configuration."
    )
    assert "5 hours before" in older.summary
    assert newest.strength > older.strength
    assert [name for name, _ in tools.calls].count("get_commit_changes") == 1


async def test_unreadable_commit_still_reports_the_deployment():
    report, _ = await investigate(
        get_recent_deployments={"deployments": [deployed(timedelta(minutes=12))]},
        get_commit_changes="GitHub answered with status 404",
    )
    assert len(report.evidence) == 1
    assert report.quality is Quality.PARTIAL


async def test_no_deployments():
    report, _ = await investigate(get_recent_deployments={"deployments": []})
    assert (report.quality, report.evidence) == (Quality.GOOD, [])
    assert "No deployments in the 24 hours" in report.summary


async def test_github_not_set_up():
    report, _ = await investigate()
    assert report.quality is Quality.MISSING
