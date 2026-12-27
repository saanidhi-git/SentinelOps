import pytest
from agent_helpers import NO_LLM, make_incident
from agents._base.report import AgentReport, Evidence, Quality
from agents._base.summarizer import Summarizer
from agents.router_agent.agent import RouterAgent
from agents.synthesis_agent import SynthesisAgent

GOOD, PARTIAL, MISSING = Quality.GOOD, Quality.PARTIAL, Quality.MISSING


async def combine(*reports):
    incident = make_incident()
    plan = await RouterAgent(NO_LLM).plan(incident)
    return await SynthesisAgent(Summarizer(NO_LLM)).combine(incident, plan, list(reports))


def report(agent, quality=GOOD, strengths=(), problems=()):
    evidence = [Evidence(id=f"{agent}:{s}", summary=f"{agent} {s}.", strength=s) for s in strengths]
    return AgentReport(
        agent=agent, quality=quality, summary="", evidence=evidence, problems=list(problems)
    )


async def test_evidence_from_all_agents_is_ranked():
    result = await combine(
        report("metrics", strengths=[0.3, 0.9]),
        report("logs", PARTIAL, strengths=[0.5], problems=["slow"]),
    )
    assert [item.id for item in result.evidence] == ["metrics:0.9", "logs:0.5", "metrics:0.3"]
    assert (result.quality, result.problems) == (PARTIAL, ["logs: slow"])
    assert result.summary.startswith("metrics 0.9.")


@pytest.mark.parametrize(
    ("qualities", "overall", "text"),
    [
        ((GOOD, GOOD), GOOD, "No unusual signals were found."),
        ((GOOD, MISSING), PARTIAL, "some checks failed"),
        ((MISSING, MISSING), MISSING, "nothing is known yet"),
    ],
)
async def test_nothing_found_is_different_from_not_checked(qualities, overall, text):
    result = await combine(report("metrics", qualities[0]), report("logs", qualities[1]))
    assert result.quality is overall
    assert text in result.summary
