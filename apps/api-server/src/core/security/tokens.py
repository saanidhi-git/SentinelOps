"""Signed login tokens (JWT)."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt

from core.config import Settings
from core.exceptions import AuthenticationError

_ALGORITHM = "HS256"
_ISSUER = "sentinelops"


def create_token(user_id: uuid.UUID, settings: Settings) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iss": _ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=settings.auth_token_minutes),
    }
    return jwt.encode(claims, settings.auth_secret_key.get_secret_value(), algorithm=_ALGORITHM)


def read_token(token: str, settings: Settings) -> uuid.UUID:
    """Return the user id, or raise if the token is forged, expired or incomplete."""
    try:
        claims = jwt.decode(
            token,
            settings.auth_secret_key.get_secret_value(),
            algorithms=[_ALGORITHM],
            issuer=_ISSUER,
            options={"require": ["sub", "iss", "iat", "exp"]},
        )
        return uuid.UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as exc:
        raise AuthenticationError("Invalid or expired token") from exc
