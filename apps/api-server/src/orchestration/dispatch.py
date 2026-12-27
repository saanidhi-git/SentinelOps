"""Hand a queued investigation to whoever will run it."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Protocol

import structlog
from core.config import Settings
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from orchestration.runner import InvestigationRunner, open_runner

logger = structlog.get_logger(__name__)


class Dispatcher(Protocol):
    async def dispatch(self, investigation_id: uuid.UUID) -> None: ...


class InlineDispatcher:
    """Run investigations as background tasks of this process."""

    def __init__(self, runner: InvestigationRunner) -> None:
        self._runner = runner
        self._tasks: set[asyncio.Task] = set()

    async def dispatch(self, investigation_id: uuid.UUID) -> None:
        task = asyncio.create_task(self._runner.run(investigation_id))
        # asyncio keeps only a weak reference, so an unstored task could vanish.
        self._tasks.add(task)
        task.add_done_callback(self._finished)

    def _finished(self, task: asyncio.Task) -> None:
        self._tasks.discard(task)
        if not task.cancelled() and (error := task.exception()):
            logger.error("investigation_task_crashed", exc_info=error)

    async def close(self) -> None:
        """Stop running work. It can be continued later from its saved steps."""
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


class CeleryDispatcher:
    """Send investigations to Celery workers."""

    async def dispatch(self, investigation_id: uuid.UUID) -> None:
        from workers.tasks import run_investigation

        # Talking to Redis blocks, so it happens in a thread.
        await asyncio.to_thread(
            run_investigation.apply_async, args=[str(investigation_id)], retry=False
        )


@asynccontextmanager
async def open_dispatcher(
    settings: Settings, sessions: async_sessionmaker[AsyncSession]
) -> AsyncIterator[Dispatcher]:
    if settings.investigation_runner == "celery":
        yield CeleryDispatcher()
        return
    async with open_runner(settings, sessions) as runner:
        dispatcher = InlineDispatcher(runner)
        try:
            yield dispatcher
        finally:
            await dispatcher.close()
