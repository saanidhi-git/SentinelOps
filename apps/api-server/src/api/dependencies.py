"""Checks that routes ask for: database session, rate limit, signed-in user, permission."""

from collections.abc import Awaitable, Callable
from typing import Annotated

from core.exceptions import AuthenticationError, PermissionDeniedError
from core.security.permissions import Permission, has_permission
from core.security.tokens import read_token
from db.models import User
from db.repositories.user_repo import UserRepository
from db.session import get_session
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

Session = Annotated[AsyncSession, Depends(get_session)]
_bearer = HTTPBearer(auto_error=False)


def client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def limit_requests(request: Request) -> None:
    request.app.state.api_limiter.check(client_address(request))


async def limit_logins(request: Request) -> None:
    request.app.state.login_limiter.check(client_address(request))


async def get_current_user(
    request: Request,
    session: Session,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise AuthenticationError("Sign in first")
    user_id = read_token(credentials.credentials, request.app.state.settings)
    # Loaded on every request, so disabling a user or changing a role works at once.
    user = await UserRepository(session).get(user_id)
    if user is None or not user.is_active:
        raise AuthenticationError("Invalid or expired token")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require(permission: Permission) -> Callable[[User], Awaitable[User]]:
    async def check(user: CurrentUser) -> User:
        if not has_permission(user.role, permission):
            raise PermissionDeniedError(f"Your role does not allow {permission}")
        return user

    return check
