from datetime import timedelta

import pytest
from agents.deployment_agent.risk import deployment_strength, risky_changes


@pytest.mark.parametrize(
    ("path", "kinds"),
    [
        ("db/migrations/0007_add_index.py", ["database migration"]),
        ("schema.sql", ["database migration"]),
        ("config/production.yaml", ["configuration"]),
        (".env.example", ["configuration"]),
        ("web/package-lock.json", ["dependencies"]),
        ("src/orders.py", []),
        ("docs/migration-guide.md", []),
    ],
)
def test_risky_files_are_named(path, kinds):
    assert risky_changes([path, "README.md"]) == kinds


def test_recent_failed_and_risky_deployments_are_more_suspicious():
    def strength(hours, state="success", risky=0):
        return deployment_strength(timedelta(hours=hours), state, risky)

    assert strength(0.5) > strength(3) > strength(20)
    assert strength(3, "failure") > strength(3)
    assert strength(3, risky=2) > strength(3)
    assert strength(0.1, "failure", 3) <= 0.95
