import pytest
from agents.remediation_agent.playbook import actions_for
from causality.effects import SYMPTOMS
from causality.signals import SignalKind
from remediation_helpers import change_evidence, root_cause


def kinds(cause, **options):
    actions = actions_for("payment-api", root_cause(cause, **options), change_evidence())
    return [action.kind for action in actions]


@pytest.mark.parametrize("kind", sorted(set(SignalKind) - SYMPTOMS))
def test_every_possible_cause_has_a_response(kind):
    assert kinds(kind)


def test_responses_fit_the_cause():
    assert kinds("change") == ["rollback_deployment"]
    assert kinds("traffic_rise") == ["scale_out"]
    assert kinds("out_of_memory") == ["restart_service", "manual"]
    assert kinds("disk_full") == ["manual"]


def test_rollback_names_the_exact_deployment():
    [action] = actions_for("payment-api", root_cause("change"), change_evidence())
    assert action.title == "Roll back commit ab12cd3 of payment-api"
    assert action.parameters["undo_sha"].startswith("ab12cd3")
    assert action.parameters["environment"] == "production"


def test_unclear_cause_only_suggests_looking():
    assert kinds("change", verdict="unknown") == ["manual"]
