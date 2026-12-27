import uuid

import pytest
from agent_helpers import NOON
from agents._base.report import IncidentContext, Quality, quality_of
from db.models import Incident, Severity


def test_agents_never_see_secrets_from_the_alert():
    incident = Incident(
        id=uuid.uuid4(),
        title="Login failed for asha@example.com",
        summary="password=hunter2",
        service="auth",
        severity=Severity.HIGH,
        created_at=NOON,
    )
    context = IncidentContext.from_incident(incident)
    assert "asha@" not in context.title
    assert "hunter2" not in context.summary
    assert context.service == "auth"


@pytest.mark.parametrize(
    ("checks", "problems", "quality"),
    [(5, 0, Quality.GOOD), (5, 2, Quality.PARTIAL), (5, 5, Quality.MISSING)],
)
def test_quality_depends_on_failed_checks(checks, problems, quality):
    assert quality_of(checks, problems) is quality
