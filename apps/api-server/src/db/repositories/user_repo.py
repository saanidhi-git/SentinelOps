"""Reads and writes for users. The caller decides when to commit."""

import uuid

from core.exceptions import ConflictError
from core.security.permissions import Role
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, *, username: str, password_hash: str, role: Role) -> User:
        user = User(username=username.lower(), password_hash=password_hash, role=role)
        try:
            async with self._session.begin_nested():
                self._session.add(user)
        except IntegrityError as exc:
            raise ConflictError("Username is already taken") from exc
        return user

    async def get(self, user_id: uuid.UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def get_by_username(self, username: str) -> User | None:
        return await self._session.scalar(select(User).where(User.username == username.lower()))
