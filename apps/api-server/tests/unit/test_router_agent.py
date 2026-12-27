import json

import pytest
from agent_helpers import NO_LLM, llm_with, make_incident
from agents.router_agent.agent import EVERYONE, RouterAgent
from core.resilience.fallback_classifier import IncidentCategory
from db.models import Severity
from llm_helpers import FakeProvider, completion


def router_saying(category, confidence):
    body = {"category": category, "confidence": confidence, "reason": "test"}
    return RouterAgent(llm_with(FakeProvider("a", completion(json.dumps(body)))))


async def test_confident_network_incident_skips_deployments():
    plan = await router_saying("network", 0.9).plan(make_incident())
    assert plan.specialists == ["metrics", "logs"]
    assert plan.source == "llm"


@pytest.mark.parametrize(
    ("category", "confidence", "severity"),
    [
        ("network", 0.5, Severity.LOW),
        ("network", 0.9, Severity.CRITICAL),
        ("deployment", 0.9, Severity.LOW),
        ("unknown", 1.0, Severity.LOW),
    ],
)
async def test_everyone_looks_when_unsure_or_serious(category, confidence, severity):
    plan = await router_saying(category, confidence).plan(make_incident(severity=severity))
    assert plan.specialists == EVERYONE


async def test_rules_never_skip_a_specialist():
    incident = make_incident(title="DNS network packet loss, host unreachable, TLS certificate")
    plan = await RouterAgent(NO_LLM).plan(incident)
    assert (plan.category, plan.source) == (IncidentCategory.NETWORK, "rules")
    assert plan.specialists == EVERYONE
