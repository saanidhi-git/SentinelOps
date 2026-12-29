import uuid

import pytest
from agent_helpers import NO_LLM
from agents.rootcause_agent.agent import RootCauseAgent
from core.security.permissions import Role
from db.models import Base, Review, User
from db.session import create_engine, create_session_factory
from evaluation.replay import replay_reviewed
from feedback.reviews import Assessment, save_review
from review_helpers import BAD_DEPLOYMENT, add_incident, investigate, resolve
from sqlalchemy import update


@pytest.fixture
async def sessions(database_url):
    engine = create_engine(database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield create_session_factory(engine)
    await engine.dispose()


async def reviewed(sessions, *evidence, investigated=True, cause="change"):
    incident_id = await add_incident(sessions)
    if investigated:
        await investigate(sessions, incident_id, *evidence)
    await resolve(sessions, incident_id)
    user = User(id=uuid.uuid4(), username="ann", password_hash="x", role=Role.ADMIN)
    async with sessions() as session:
        await save_review(
            session, incident_id, user, cause=cause, explanation="x", action_helped=None
        )
    return incident_id


async def test_answers_of_then_and_now_are_compared(sessions):
    changed = await reviewed(sessions, *BAD_DEPLOYMENT)
    same = await reviewed(sessions, cause="cpu")
    await reviewed(sessions, investigated=False)
    async with sessions() as session:
        # As if the rules of that time had blamed something else.
        await session.execute(
            update(Review).where(Review.incident_id == changed).values(suspected_cause="cpu")
        )
        await session.commit()
        replays = await replay_reviewed(session, RootCauseAgent(NO_LLM))
    found = {replay.incident_id: (replay.then, replay.now) for replay in replays}
    assert found == {
        changed: (Assessment.WRONG, Assessment.CORRECT),
        same: (Assessment.MISSED, Assessment.MISSED),
    }
