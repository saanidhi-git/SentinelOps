import uuid

import pytest
from core.exceptions import ConflictError
from core.security.permissions import Role
from db.models import Base, User
from db.repositories.approval_repo import ApprovalRepository
from db.session import create_engine, create_session_factory
from feedback.reviews import Assessment, assess, measure_accuracy, save_review
from orchestration.approvals import approve, reject
from review_helpers import BAD_DEPLOYMENT, add_incident, investigate, resolve


@pytest.fixture
async def sessions(database_url):
    engine = create_engine(database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield create_session_factory(engine)
    await engine.dispose()


def person() -> User:
    return User(id=uuid.uuid4(), username="ann", password_hash="x", role=Role.ADMIN)


async def review(sessions, incident_id, cause="change", helped=None):
    async with sessions() as session:
        return await save_review(
            session, incident_id, person(), cause=cause, explanation="x", action_helped=helped
        )


async def decide(sessions, incident_id, decision, **options):
    async with sessions() as session:
        [approval] = await ApprovalRepository(session).list_for(incident_id)
        await decision(session, approval.id, person(), note="", **options)


@pytest.mark.parametrize(
    ("suspected", "cause", "expected"),
    [
        ("change", "change", Assessment.CORRECT),
        ("change", "cpu", Assessment.WRONG),
        ("change", "something_else", Assessment.WRONG),
        (None, "cpu", Assessment.MISSED),
        ("change", "not_found", Assessment.UNCLEAR),
        (None, "not_found", Assessment.UNCLEAR),
    ],
)
def test_assessment(suspected, cause, expected):
    assert assess(suspected, cause) is expected


async def test_review_remembers_what_was_suspected_and_done(sessions):
    incident_id = await add_incident(sessions)
    await investigate(sessions, incident_id, *BAD_DEPLOYMENT)
    await decide(sessions, incident_id, approve, option=0, executor=None)
    await resolve(sessions, incident_id)
    saved = await review(sessions, incident_id, helped=True)
    assert (saved.verdict, saved.suspected_cause) == ("likely", "change")
    assert (saved.action, saved.action_helped) == ("rollback_deployment", True)


async def test_unclear_investigation_suspects_nothing(sessions):
    incident_id = await add_incident(sessions)
    await investigate(sessions, incident_id)
    await resolve(sessions, incident_id)
    saved = await review(sessions, incident_id)
    assert (saved.verdict, saved.suspected_cause, saved.action) == ("unknown", None, None)


async def test_incident_without_investigation_can_be_reviewed(sessions):
    incident_id = await add_incident(sessions)
    await resolve(sessions, incident_id)
    assert (await review(sessions, incident_id)).verdict is None


async def test_unfinished_incident_is_refused(sessions):
    with pytest.raises(ConflictError, match="Resolve"):
        await review(sessions, await add_incident(sessions))


async def test_action_that_never_happened_cannot_have_helped(sessions):
    incident_id = await add_incident(sessions)
    await investigate(sessions, incident_id, *BAD_DEPLOYMENT)
    await decide(sessions, incident_id, reject)
    await resolve(sessions, incident_id)
    with pytest.raises(ConflictError, match="cannot have helped"):
        await review(sessions, incident_id, helped=True)
    assert (await review(sessions, incident_id)).action is None


async def test_action_that_failed_does_not_count(sessions):
    class Unreachable:
        async def send(self, request_id, action):
            return "failed", "Receiver could not be reached"

    incident_id = await add_incident(sessions)
    await investigate(sessions, incident_id, *BAD_DEPLOYMENT)
    await decide(sessions, incident_id, approve, option=0, executor=Unreachable())
    await resolve(sessions, incident_id)
    assert (await review(sessions, incident_id)).action is None


async def test_accuracy(sessions):
    for cause, helped in (("change", True), ("change", None), ("cpu", False)):
        incident_id = await add_incident(sessions)
        await investigate(sessions, incident_id, *BAD_DEPLOYMENT)
        await decide(sessions, incident_id, approve, option=0, executor=None)
        await resolve(sessions, incident_id)
        await review(sessions, incident_id, cause, helped)
    incident_id = await add_incident(sessions)
    await investigate(sessions, incident_id)
    await resolve(sessions, incident_id)
    await review(sessions, incident_id, "disk_full")

    async with sessions() as session:
        accuracy = await measure_accuracy(session)
    assert accuracy.verdicts == {
        "likely": {"correct": 2, "wrong": 1},
        "unknown": {"missed": 1},
    }
    record = accuracy.actions["rollback_deployment"]
    assert (record.helped, record.did_not_help) == (1, 1)
