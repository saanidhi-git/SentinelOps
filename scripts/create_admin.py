"""Create the first admin account. Usage: python scripts/create_admin.py <username>"""

import asyncio
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api-server/src"))

from api.schemas.auth import UserCreate  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.exceptions import ConflictError  # noqa: E402
from core.security.passwords import hash_password  # noqa: E402
from core.security.permissions import Role  # noqa: E402
from db.models import Base  # noqa: E402
from db.repositories.audit_repo import AuditRepository  # noqa: E402
from db.repositories.user_repo import UserRepository  # noqa: E402
from db.session import create_engine, create_session_factory  # noqa: E402
from pydantic import ValidationError  # noqa: E402


async def create_admin(username: str, password: str) -> None:
    account = UserCreate(username=username, password=password, role=Role.ADMIN)
    settings = get_settings()
    engine = create_engine(settings.sqlalchemy_url)
    try:
        if settings.app_env != "production":
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
        async with create_session_factory(engine)() as session:
            user = await UserRepository(session).create(
                username=account.username,
                password_hash=hash_password(account.password.get_secret_value()),
                role=account.role,
            )
            await AuditRepository(session).record(
                "user.created", actor_id=None, target=str(user.id), role=user.role
            )
            await session.commit()
    finally:
        await engine.dispose()


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    password = getpass.getpass("Password (at least 12 characters): ")
    if password != getpass.getpass("Repeat password: "):
        sys.exit("Passwords do not match")
    # psycopg cannot use the default event loop on Windows.
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    try:
        asyncio.run(create_admin(sys.argv[1], password))
    except ValidationError as exc:
        sys.exit("\n".join(f"{e['loc'][0]}: {e['msg']}" for e in exc.errors()))
    except ConflictError as exc:
        sys.exit(exc.message)
    print(f"Admin {sys.argv[1]} created")


if __name__ == "__main__":
    main()
