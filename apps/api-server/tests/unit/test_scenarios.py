from pathlib import Path

import pytest
from pydantic import ValidationError
from simulation.scenario import Scenario, load_scenarios

SHIPPED = Path(__file__).resolve().parents[4] / "configs/scenarios.yaml"


def test_shipped_scenarios_are_valid_and_varied():
    scenarios = load_scenarios(SHIPPED)
    assert len({scenario.cause for scenario in scenarios}) >= 10


@pytest.mark.parametrize("wrong", [{"cause": "errors"}, {"cause": "aliens"}, {"typo": 1}])
def test_mistakes_are_refused(wrong):
    with pytest.raises(ValidationError):
        Scenario.model_validate({"name": "x", "title": "x", "service": "x", "cause": None} | wrong)


def test_two_scenarios_cannot_share_a_service(tmp_path):
    path = tmp_path / "scenarios.yaml"
    path.write_text(
        "scenarios:\n"
        "  - {name: a, title: a, service: api, cause: null}\n"
        "  - {name: b, title: b, service: api, cause: null}\n"
    )
    with pytest.raises(ValueError, match="own service"):
        load_scenarios(path)
