"""Run migrations against the database from the application's settings."""

import asyncio
import sys

from alembic import context
from core.config import get_settings
from db.models import Base
from db.models.base import UTCDateTime
from db.session import create_engine
from sqlalchemy import Connection, Enum


def render_type(kind: str, item: object, autogen_context: object) -> str | bool:
    """Write plain types, so old migrations keep working when the application's types change."""
    if kind == "type" and isinstance(item, UTCDateTime):
        return "sa.DateTime(timezone=True)"
    if kind == "type" and isinstance(item, Enum):
        return f"sa.String(length={item.length})"
    return False


def migrate(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, render_item=render_type)
    with context.begin_transaction():
        context.run_migrations()


async def run() -> None:
    engine = create_engine(get_settings().sqlalchemy_url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(migrate)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Printing SQL without a database (--sql) is not supported")
# psycopg cannot use the default event loop on Windows.
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
asyncio.run(run())
