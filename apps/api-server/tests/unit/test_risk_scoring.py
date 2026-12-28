from agents.remediation_agent.playbook import Action, ActionKind
from agents.risk_agent.scoring import RiskLevel, score_risk
from agents.risk_agent.topology import Topology

TOPOLOGY = Topology(
    services={
        "web": {"critical": True, "depends_on": ["orders"]},
        "orders": {"critical": True},
        "reports": {},
    }
)


def risk(kind, service="reports", confidence=0.9, risky=()):
    action = Action(
        kind=ActionKind(kind), title="", reason="", parameters={"service": service}
    )
    return score_risk(
        action, confidence=confidence, risky_changes=list(risky), topology=TOPOLOGY
    )


def test_small_action_on_a_minor_service_is_low():
    result = risk("scale_out")
    assert (result.level, result.reasons, result.affected_services) == (RiskLevel.LOW, [], [])


def test_critical_service_with_dependents_is_riskier():
    result = risk("rollback_deployment", "orders")
    assert result.level is RiskLevel.MEDIUM
    assert result.affected_services == ["web"]


def test_rolling_back_over_a_migration_is_high():
    result = risk("rollback_deployment", risky=["database migration"])
    assert result.level is RiskLevel.HIGH
    assert "changed the database" in result.reasons[0]
    # A restart does not touch the database.
    assert risk("restart_service", risky=["database migration"]).level is RiskLevel.LOW


def test_doubt_and_unknown_services_add_risk():
    assert risk("restart_service", confidence=0.5).score > risk("restart_service").score
    assert risk("restart_service", "mystery").score > risk("restart_service").score
