from agent_helpers import make_incident
from agents._base.report import Quality
from agents.remediation_agent.agent import RemediationAgent
from agents.risk_agent.topology import Topology
from agents.synthesis_agent import Synthesis
from core.resilience.fallback_classifier import IncidentCategory
from remediation_helpers import change_evidence, root_cause


def propose(cause, evidence):
    synthesis = Synthesis(
        category=IncidentCategory.UNKNOWN,
        quality=Quality.GOOD,
        summary="",
        evidence=evidence,
        problems=[],
    )
    return RemediationAgent(Topology()).propose(make_incident(), synthesis, cause)


def test_migration_in_the_blamed_deployment_raises_the_risk():
    safe = propose(root_cause("change"), change_evidence()).options[0]
    risky = propose(root_cause("change"), change_evidence("database migration")).options[0]
    assert risky.risk.score > safe.risk.score


def test_manual_steps_need_no_approval():
    plan = propose(root_cause("out_of_memory"), [])
    assert len(plan.options) == 2
    assert [option.action.kind for option in plan.needing_approval] == ["restart_service"]
