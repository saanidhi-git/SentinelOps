import pytest
from core.exceptions import ConflictError
from core.security.permissions import Role
from db.repositories.user_repo import UserRepository


async def test_username_lookup_ignores_case(session):
    repo = UserRepository(session)
    user = await repo.create(username="Asha", password_hash="x", role=Role.OPERATOR)
    assert (await repo.get_by_username("ASHA")).id == user.id
    assert await repo.get_by_username("nobody") is None


async def test_duplicate_username_is_refused_and_session_still_works(session):
    repo = UserRepository(session)
    await repo.create(username="asha", password_hash="x", role=Role.VIEWER)
    with pytest.raises(ConflictError):
        await repo.create(username="ASHA", password_hash="y", role=Role.ADMIN)
    assert (await repo.get_by_username("asha")).role is Role.VIEWER
