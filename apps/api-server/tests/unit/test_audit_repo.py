import uuid

from db.repositories.audit_repo import AuditRepository


async def test_entries_are_kept_newest_first(session):
    repo, actor = AuditRepository(session), uuid.uuid4()
    await repo.record("login.failed", actor_id=None)
    await repo.record("incident.status_changed", actor_id=actor, target="abc", to="resolved")

    newest, oldest = await repo.list()
    assert (newest.actor_id, newest.target, newest.details) == (actor, "abc", {"to": "resolved"})
    assert oldest.action == "login.failed"


async def test_rolled_back_change_leaves_no_entry(session):
    repo = AuditRepository(session)
    await repo.record("incident.created", actor_id=None)
    await session.rollback()
    assert await repo.list() == []
