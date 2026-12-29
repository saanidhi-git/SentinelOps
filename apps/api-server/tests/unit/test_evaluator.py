from pathlib import Path

from agent_helpers import NO_LLM
from evaluation.evaluator import CaseResult, Evaluation, evaluate, simple_guess
from signal_helpers import deployment, log, metric
from simulation.scenario import load_scenarios

SHIPPED = Path(__file__).resolve().parents[4] / "configs/scenarios.yaml"


def case(expected, found, verdict="likely", guess=None):
    return CaseResult(
        scenario="x",
        expected=expected,
        found=found,
        verdict=verdict,
        confidence=0.5,
        simple_guess=guess,
    )


def test_counts():
    result = Evaluation(
        cases=[
            case("cpu", "cpu", guess="cpu"),
            case("cpu", "change"),
            case(None, None, "unknown"),
            case(None, "cpu", "possible"),
        ]
    )
    assert result.accuracy == 0.5
    assert result.simple_accuracy == 0.75
    assert result.by_verdict() == {"likely": (1, 2), "unknown": (1, 1), "possible": (0, 1)}


def test_simple_guess():
    errors, disk = metric("error_rate"), log(1, "disk full")
    assert simple_guess([errors, disk, deployment(before=300)]) == "change"
    assert simple_guess([errors, disk]) == "disk_full"
    assert simple_guess([errors]) is None


async def test_rules_did_not_get_worse():
    """If this fails after a change to the rules, run scripts/evaluate.py to see where."""
    result = await evaluate(load_scenarios(SHIPPED), NO_LLM)
    wrong = {item.scenario for item in result.cases if not item.correct}
    # Known weaknesses, explained in docs/evaluation.md. Remove one here once it is solved.
    assert wrong <= {
        "database-dies-after-harmless-deployment",
        "dependency-slows-down-after-harmless-deployment",
        "disk-full-in-unusual-words",
    }
    assert result.accuracy > result.simple_accuracy
