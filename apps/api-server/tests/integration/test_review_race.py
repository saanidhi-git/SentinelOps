"""Reviews on PostgreSQL, where two people can really write at the same moment."""

import asyncio
import uuid

from core.security.permissions import Role
from db.models import User
from feedback.reviews import measure_accuracy, save_review
from review_helpers import BAD_DEPLOYMENT, add_incident, investigate, resolve


async def test_simultaneous_reviews_do_not_collide(sessions):
    incident_id = await add_incident(sessions)
    await investigate(sessions, incident_id, *BAD_DEPLOYMENT)
    await resolve(sessions, incident_id)

    async def review():
        user = User(id=uuid.uuid4(), username="ann", password_hash="x", role=Role.OPERATOR)
        async with sessions() as session:
            await save_review(
                session, incident_id, user, cause="change", explanation="x", action_helped=None
            )

    await asyncio.gather(*(review() for _ in range(5)))
    async with sessions() as session:
        accuracy = await measure_accuracy(session)
    assert accuracy.verdicts == {"likely": {"correct": 1}}
