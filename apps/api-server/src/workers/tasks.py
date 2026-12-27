import asyncio
import sys
import uuid

from core.config import get_settings
from core.logging import configure_logging
from db.session import create_engine, create_session_factory
from orchestration.runner import open_runner

from workers.celery_app import celery_app


@celery_app.task(name="investigations.run")
def run_investigation(investigation_id: str) -> None:
    # psycopg cannot use the default event loop on Windows.
    factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    with asyncio.Runner(loop_factory=factory) as runner:
        runner.run(_run(uuid.UUID(investigation_id)))


async def _run(investigation_id: uuid.UUID) -> None:
    settings = get_settings()
    configure_logging(settings)
    # Database connections belong to one event loop, and every task has its own.
    engine = create_engine(settings.sqlalchemy_url)
    try:
        async with open_runner(settings, create_session_factory(engine)) as runner:
            await runner.run(investigation_id)
    finally:
        await engine.dispose()
