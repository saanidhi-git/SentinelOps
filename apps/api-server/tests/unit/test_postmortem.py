import uuid
from datetime import timedelta

from agent_helpers import NOON
from db.models import (
    Approval,
    ApprovalStatus,
    Incident,
    IncidentStatus,
    Investigation,
    InvestigationStatus,
    Review,
    Severity,
)
from feedback.postmortem import render
from review_helpers import BAD_DEPLOYMENT, steps_for
from signal_helpers import log


def at(minutes):
    return NOON + timedelta(minutes=minutes)


def incident(**changes):
    fields = {
        "title": "Payments fail",
        "source": "test",
        "service": "payment-api",
        "severity": Severity.HIGH,
        "status": IncidentStatus.RESOLVED,
        "created_at": at(0),
        "updated_at": at(95),
    }
    return Incident(**(fields | changes))


INVESTIGATION = Investigation(
    status=InvestigationStatus.COMPLETED, created_at=at(1), finished_at=at(2)
)


def approval(steps, **changes):
    fields = {
        "options": steps["remediation"]["options"],
        "status": ApprovalStatus.ACCEPTED,
        "chosen_option": 0,
        "decided_at": at(5),
    }
    return Approval(**(fields | changes))


def review(**changes):
    fields = {"cause": "change", "explanation": "Wrong timeout.", "action_helped": True}
    return Review(incident_id=uuid.uuid4(), **(fields | changes))


async def test_complete_write_up():
    steps = await steps_for(*BAD_DEPLOYMENT)
    text = render(incident(), [INVESTIGATION], steps, [approval(steps)], review())
    timeline = text.split("## Timeline\n\n")[1].split("\n\n")[0].splitlines()
    assert timeline == [
        "- 2026-01-01 11:48:00 UTC: First seen: Deployed 12 minutes before.",
        "- 2026-01-01 12:00:00 UTC: Alert received",
        "- 2026-01-01 12:01:00 UTC: Investigation started",
        "- 2026-01-01 12:02:00 UTC: Investigation finished",
        "- 2026-01-01 12:05:00 UTC: Approved: Roll back commit ab12cd3 of payment-api",
        "- 2026-01-01 13:35:00 UTC: Incident resolved",
    ]
    assert "(after 1 h 35 min)" in text
    assert "**Suspected:** A recent deployment (likely)" in text
    assert "**Confirmed by a person:** change\n\nWrong timeout." in text
    assert "Roll back commit ab12cd3 of payment-api: sent and accepted" in text
    assert "the last action helped" in text


def test_nothing_known_is_said_openly():
    text = render(incident(updated_at=at(0)), [], {}, [], None)
    assert "less than a minute" in text
    assert "No investigation was completed." in text
    assert "nothing was clear enough to name" in text
    assert "not reviewed yet" in text
    assert "No suggested action was approved." in text


async def test_rejected_and_undecided_approvals():
    steps = await steps_for(*BAD_DEPLOYMENT)
    rejected = approval(steps, status=ApprovalStatus.REJECTED, chosen_option=None)
    withdrawn = approval(
        steps, status=ApprovalStatus.WITHDRAWN, chosen_option=None, decided_at=None
    )
    text = render(incident(), [], steps, [rejected, withdrawn], None)
    assert text.count("Suggested actions rejected") == 1
    assert "No suggested action was approved." in text


async def test_outside_text_cannot_add_markup_or_leak_secrets():
    steps = await steps_for(log(1, "<script>x</script> password=hunter2"))
    text = render(
        incident(title="a\n# Fake heading\n![x](http://evil.test)"), [], steps, [], review()
    )
    assert "\n# Fake heading" not in text
    assert "![x]" not in text
    assert "<script>" not in text.replace("\\<", "")
    assert "hunter2" not in text


async def test_long_evidence_is_shortened():
    steps = await steps_for(*[log(n, f"error {n}") for n in range(12)])
    assert "- and 2 more" in render(incident(), [], steps, [], None)
