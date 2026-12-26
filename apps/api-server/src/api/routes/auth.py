import asyncio
from functools import lru_cache
from typing import Annotated

from core.exceptions import AuthenticationError
from core.security.passwords import hash_password, verify_password
from core.security.permissions import Permission
from core.security.tokens import create_token
from db.models import User
from db.repositories.audit_repo import AuditRepository
from db.repositories.user_repo import UserRepository
from fastapi import APIRouter, Depends, Request

from api.dependencies import CurrentUser, Session, limit_logins, require
from api.schemas.auth import LoginRequest, TokenResponse, UserCreate, UserRead

router = APIRouter(prefix="/auth", tags=["auth"])


@lru_cache
def _placeholder_hash() -> str:
    return hash_password("placeholder")


def _password_matches(password: str, user: User | None) -> bool:
    # An unknown username does the same slow work, so timing does not reveal who exists.
    stored = user.password_hash if user else _placeholder_hash()
    return verify_password(password, stored) and user is not None


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(limit_logins)])
async def login(body: LoginRequest, request: Request, session: Session) -> TokenResponse:
    user = await UserRepository(session).get_by_username(body.username)
    # Hashing is slow, so it runs in a thread and does not block other requests.
    matches = await asyncio.to_thread(_password_matches, body.password.get_secret_value(), user)
    audit = AuditRepository(session)
    if user is None or not matches or not user.is_active:
        # The typed name is not stored: people sometimes type a password there.
        await audit.record("login.failed", actor_id=None, target=str(user.id) if user else "")
        await session.commit()
        raise AuthenticationError("Wrong username or password")
    await audit.record("login.succeeded", actor_id=user.id, target=str(user.id))
    await session.commit()
    settings = request.app.state.settings
    return TokenResponse(
        access_token=create_token(user.id, settings),
        expires_in=settings.auth_token_minutes * 60,
    )


@router.get("/me", response_model=UserRead)
async def me(user: CurrentUser) -> User:
    return user


@router.post("/users", response_model=UserRead, status_code=201)
async def create_user(
    body: UserCreate,
    session: Session,
    admin: Annotated[User, Depends(require(Permission.USER_MANAGE))],
) -> User:
    password_hash = await asyncio.to_thread(hash_password, body.password.get_secret_value())
    user = await UserRepository(session).create(
        username=body.username, password_hash=password_hash, role=body.role
    )
    await AuditRepository(session).record(
        "user.created", actor_id=admin.id, target=str(user.id), role=user.role
    )
    await session.commit()
    return user
