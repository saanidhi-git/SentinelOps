import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from core.config import Settings
from core.exceptions import AuthenticationError
from core.security.tokens import create_token, read_token

SECRET = "unit-test-secret-that-is-long-enough"


@pytest.fixture
def settings():
    return Settings(_env_file=None, auth_secret_key=SECRET)


def claims(**changes):
    now = datetime.now(UTC)
    base = {
        "sub": str(uuid.uuid4()),
        "iss": "sentinelops",
        "iat": now,
        "exp": now + timedelta(minutes=5),
    }
    return {key: value for key, value in (base | changes).items() if value is not None}


def test_token_round_trip(settings):
    user_id = uuid.uuid4()
    assert read_token(create_token(user_id, settings), settings) == user_id


@pytest.mark.parametrize(
    "token",
    [
        "not-a-token",
        jwt.encode(claims(), "a-different-secret-of-enough-length!", algorithm="HS256"),
        jwt.encode(claims(), None, algorithm="none"),
        jwt.encode(claims(exp=datetime.now(UTC) - timedelta(minutes=1)), SECRET),
        jwt.encode(claims(exp=None), SECRET),
        jwt.encode(claims(iss="someone-else"), SECRET),
        jwt.encode(claims(sub="not-a-uuid"), SECRET),
    ],
    ids=["garbage", "wrong-key", "unsigned", "expired", "no-expiry", "wrong-issuer", "bad-user"],
)
def test_bad_tokens_are_rejected(settings, token):
    with pytest.raises(AuthenticationError):
        read_token(token, settings)
