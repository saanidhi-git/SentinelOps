import uuid

import pytest
from core.exceptions import NotFoundError
from db.repositories.incident_repo import IncidentRepository
from db.repositories.review_repo import ReviewRepository


async def save(session, incident_id=None, **changes):
    if incident_id is None:
        incident = await IncidentRepository(session).create(
            title="x", source="test", service="api", severity="high"
        )
        incident_id = incident.id
    values = {
        "cause": "change",
        "explanation": "Bad config",
        "verdict": "likely",
        "suspected_cause": "change",
        "action": "restart_service",
        "action_helped": True,
        "reviewed_by": uuid.uuid4(),
    }
    return await ReviewRepository(session).save(incident_id, **(values | changes))


async def test_saving_again_replaces_the_review(session):
    first = await save(session)
    await save(session, first.incident_id, cause="cpu", action_helped=None)
    found = await ReviewRepository(session).get(first.incident_id)
    assert (found.cause, found.action_helped) == ("cpu", None)


async def test_missing_review(session):
    repo = ReviewRepository(session)
    assert await repo.find(uuid.uuid4()) is None
    with pytest.raises(NotFoundError):
        await repo.get(uuid.uuid4())


async def test_counts(session):
    await save(session)
    await save(session)
    await save(session, cause="cpu", action_helped=False)
    # Neither an investigation nor a known result: nothing to count.
    await save(session, verdict=None, suspected_cause=None, action_helped=None)
    repo = ReviewRepository(session)
    assert sorted(await repo.count_findings()) == [
        ("likely", "change", "change", 2),
        ("likely", "change", "cpu", 1),
    ]
    assert sorted(await repo.count_actions()) == [
        ("restart_service", False, 1),
        ("restart_service", True, 2),
    ]
