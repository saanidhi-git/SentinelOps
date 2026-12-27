"""Two people approve at the same moment. Only a real database server can prove this."""

import asyncio

from approval_helpers import finish_with, new_incident, suggestion
from core.exceptions import ConflictError
from core.security.permissions import Role
from db.models import User
from db.repositories.approval_repo import ApprovalRepository
from orchestration.approvals import approve


async def test_action_is_sent_once_when_two_people_approve(sessions):
    sent = []

    class Slow:
        async def send(self, request_id, action):
            sent.append(request_id)
            await asyncio.sleep(0.2)
            return "accepted", "ok"

    incident_id = await new_incident(sessions)
    await finish_with(sessions, incident_id, suggestion())
    async with sessions() as session:
        users = [User(username=n, password_hash="x", role=Role.ADMIN) for n in ("ann", "bob")]
        session.add_all(users)
        await session.commit()
        [approval] = await ApprovalRepository(session).list_open()

    async def click(user):
        async with sessions() as session:
            return await approve(
                session, approval.id, user, option=0, note="", executor=Slow()
            )

    results = await asyncio.gather(*map(click, users), return_exceptions=True)
    assert sent == [approval.id]
    assert sum(isinstance(result, ConflictError) for result in results) == 1
