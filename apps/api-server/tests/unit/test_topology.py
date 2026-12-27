import pytest
from agents.risk_agent.topology import Topology
from core.config import Settings
from pydantic import ValidationError


def topology(**depends_on):
    return Topology(services={name: {"depends_on": names} for name, names in depends_on.items()})


def test_indirect_dependents_are_found_even_in_a_circle():
    services = topology(web=["orders"], orders=["db"], db=[], other=[])
    assert services.dependents_of("db") == ["orders", "web"]
    assert services.dependents_of("web") == []
    assert topology(a=["b"], b=["a"]).dependents_of("a") == ["b"]


def test_project_file_is_valid():
    loaded = Topology.load(Settings(_env_file=None).topology_path)
    assert loaded.dependents_of("auth-service") == ["api-gateway", "payment-api"]


def test_missing_file_is_empty_but_mistakes_are_errors(tmp_path):
    assert Topology.load(tmp_path / "missing.yaml").services == {}
    with pytest.raises(ValidationError, match="unknown services"):
        topology(web=["typo"])
