import uuid

import pytest
from agent_helpers import make_incident
from agents.synthesis_agent import Synthesis
from core.config import Settings
from core.security.permissions import Role
from db.models import Base, User
from db.repositories.approval_repo import ApprovalRepository
from db.session import create_engine, create_session_factory
from feedback.reviews import save_review
from memory.long_term.incident_memory import describe, open_memory
from orchestration.approvals import approve
from review_helpers import BAD_DEPLOYMENT, add_incident, investigate, resolve, steps_for

PERSON = {"username": "ann", "password_hash": "x", "role": Role.ADMIN}


@pytest.fixture
async def sessions(database_url):
    engine = create_engine(database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield create_session_factory(engine)
    await engine.dispose()


@pytest.fixture
async def memory(sessions):
    async with open_memory(Settings(_env_file=None, app_env="test"), sessions) as opened:
        yield opened


async def past_incident(sessions, *, cause="change", helped=None, reviewed=True, **fields):
    user = User(id=uuid.uuid4(), **PERSON)
    incident_id = await add_incident(sessions, **fields)
    await investigate(sessions, incident_id, *BAD_DEPLOYMENT)
    async with sessions() as session:
        [approval] = await ApprovalRepository(session).list_for(incident_id)
        await approve(session, approval.id, user, option=0, note="", executor=None)
    await resolve(sessions, incident_id)
    if reviewed:
        async with sessions() as session:
            await save_review(
                session,
                incident_id,
                user,
                cause=cause,
                explanation="Timeout too short, password=hunter2",
                action_helped=helped,
            )
    return incident_id


async def recall(memory, **incident):
    synthesis = Synthesis.model_validate((await steps_for(*BAD_DEPLOYMENT))["synthesis"])
    fields = {"title": "Payments fail again"} | incident
    return await memory.recall(make_incident(**fields), synthesis)


async def test_similar_reviewed_incident_is_found(sessions, memory):
    known = await past_incident(sessions, helped=True)
    await past_incident(sessions, title="Payments fail", reviewed=False)
    result = await recall(memory)
    [match] = result.similar
    assert (match.incident_id, match.cause, match.action_helped) == (known, "change", True)
    assert match.action == "rollback_deployment"
    assert "hunter2" not in match.explanation
    assert result.problems == []


async def test_reviews_written_later_are_noticed(sessions, memory):
    assert (await recall(memory)).similar == []
    known = await past_incident(sessions)
    assert [match.incident_id for match in (await recall(memory)).similar] == [known]


async def test_unrelated_incidents_are_left_out(sessions, memory):
    await past_incident(sessions, title="Search index rebuild stuck behind nightly backup job")
    assert (await recall(memory, title="Login page certificate expired")).similar == []


async def test_closest_three_come_first_without_the_incident_itself(sessions, memory):
    ids = [await past_incident(sessions, title=f"Payments fail {w}") for w in "abcd"]
    exact = await past_incident(sessions, title="Payments fail again")
    result = await recall(memory, id=ids[0])
    assert len(result.similar) == 3
    assert result.similar[0].incident_id == exact
    assert ids[0] not in [match.incident_id for match in result.similar]


async def test_history_counts_only_the_same_service(sessions, memory):
    await past_incident(sessions, helped=True)
    await past_incident(sessions, helped=False)
    await past_incident(sessions, cause="cpu")
    await past_incident(sessions, cause="disk_full", service="search")
    history = (await recall(memory)).service
    assert history.causes == {"change": 2, "cpu": 1}
    assert history.actions["rollback_deployment"].model_dump() == {"helped": 1, "did_not_help": 1}


async def test_broken_search_is_reported_and_history_is_kept(sessions):
    await past_incident(sessions)
    settings = Settings(_env_file=None, app_env="test", qdrant_url="http://127.0.0.1:1")
    async with open_memory(settings, sessions) as memory:
        result = await recall(memory)
    assert result.problems == ["Past incidents could not be searched"]
    assert result.service.causes == {"change": 1}


async def test_description_has_no_secrets_and_works_without_an_investigation():
    text = describe("Login fails", "token=abc123", None)
    assert "Login fails" in text
    assert "abc123" not in text
