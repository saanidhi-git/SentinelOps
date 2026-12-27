from agent_helpers import NO_LLM, FakeTools, make_incident
from agents._base.report import Quality
from agents._base.summarizer import Summarizer
from agents.logs_agent.agent import LogsAgent


def pattern(example, count):
    seen = "2026-01-01T12:00:00+00:00"
    return {"example": example, "count": count, "first_seen": seen, "last_seen": seen}


async def report_for(answer):
    tools = FakeTools(search_logs=answer)
    return await LogsAgent(tools, Summarizer(NO_LLM)).investigate(make_incident())


async def test_repeated_errors_become_evidence():
    patterns = [pattern("db timeout", 90), pattern("bad header", 10)]
    report = await report_for({"lines_found": 100, "more_lines_exist": False, "patterns": patterns})
    first, second = report.evidence
    assert (first.id, first.summary) == ("logs:1", "Logged 90 times: db timeout")
    assert second.strength < first.strength <= 0.9
    assert report.quality is Quality.GOOD


async def test_quiet_logs():
    report = await report_for({"lines_found": 0, "more_lines_exist": False, "patterns": []})
    assert (report.quality, report.evidence) == (Quality.GOOD, [])
    assert report.summary == "No error lines found in the logs."


async def test_unread_lines_lower_the_quality():
    answer = {"lines_found": 1000, "more_lines_exist": True, "patterns": [pattern("x", 1000)]}
    assert (await report_for(answer)).quality is Quality.PARTIAL


async def test_loki_down():
    report = await report_for("Loki could not be reached")
    assert report.quality is Quality.MISSING
    assert report.problems == ["search_logs: Loki could not be reached"]
