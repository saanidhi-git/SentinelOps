import json

from agent_helpers import NO_LLM, llm_with, make_incident
from agents._base.report import Quality
from agents.rootcause_agent.agent import RootCauseAgent, Verdict
from agents.synthesis_agent import Synthesis
from causality.signals import SignalKind
from core.resilience.fallback_classifier import IncidentCategory
from llm_helpers import FakeProvider, completion
from signal_helpers import deployment, log, metric


async def analyze(*evidence, quality=Quality.GOOD, problems=(), llm=NO_LLM):
    synthesis = Synthesis(
        category=IncidentCategory.UNKNOWN,
        quality=quality,
        summary="",
        evidence=list(evidence),
        problems=list(problems),
    )
    return await RootCauseAgent(llm).analyze(make_incident(), synthesis)


def llm_choosing(candidate_id):
    body = json.dumps({"candidate_id": candidate_id, "explanation": "LLM reason."})
    return llm_with(FakeProvider("a", completion(body)))


BAD_DEPLOYMENT = [
    deployment(before=12),
    log(1, "NullPointerException in OrderService", before=10),
    metric("error_rate", 0.8),
]


async def test_bad_deployment():
    result = await analyze(*BAD_DEPLOYMENT)
    assert (result.cause.kind, result.verdict) == (SignalKind.CHANGE, Verdict.LIKELY)
    assert result.title == "A recent deployment"
    assert "This could have led to" in result.explanation


async def test_errors_older_than_the_deployment_clear_it():
    result = await analyze(
        deployment(before=5), log(1, "no space left on device", before=25), metric("error_rate")
    )
    assert result.cause.kind is SignalKind.DISK_FULL


async def test_memory_leak():
    result = await analyze(
        metric("memory"), log(1, "OOMKilled"), log(2, "connection refused"), metric("error_rate")
    )
    assert result.cause.kind is SignalKind.MEMORY
    # The out-of-memory error belongs to the same chain and is not a rival.
    assert not any("Almost as likely" in doubt for doubt in result.doubts)


async def test_traffic_spike():
    result = await analyze(metric("request_rate"), metric("cpu"), metric("latency_p95"))
    assert result.cause.kind is SignalKind.TRAFFIC_RISE


async def test_two_equal_causes_are_not_called_likely():
    result = await analyze(
        metric("request_rate", 0.9), deployment(before=30, strength=0.9), metric("error_rate", 0.9)
    )
    assert result.verdict is Verdict.POSSIBLE
    assert any("Almost as likely" in doubt for doubt in result.doubts)


async def test_only_symptoms_or_nothing_is_unknown():
    for evidence in ([metric("error_rate")], []):
        result = await analyze(*evidence)
        assert (result.verdict, result.cause, result.confidence) == (Verdict.UNKNOWN, None, 0)


async def test_missing_sources_lower_the_confidence():
    full = await analyze(*BAD_DEPLOYMENT)
    partial = await analyze(*BAD_DEPLOYMENT, quality=Quality.PARTIAL, problems=["logs: timeout"])
    assert partial.confidence < full.confidence
    assert "Not checked: logs: timeout" in partial.doubts


async def test_llm_can_support_or_question_but_not_replace_the_result():
    alone = await analyze(*BAD_DEPLOYMENT)
    agreeing = await analyze(*BAD_DEPLOYMENT, llm=llm_choosing("deployment:1"))
    assert (agreeing.llm_explanation, agreeing.confidence) == ("LLM reason.", alone.confidence)

    for choice in ("logs:1", "unclear"):
        doubting = await analyze(*BAD_DEPLOYMENT, llm=llm_choosing(choice))
        assert doubting.cause.kind is SignalKind.CHANGE
        assert doubting.confidence < alone.confidence
        assert doubting.llm_explanation is None
        assert any("The LLM" in doubt for doubt in doubting.doubts)
