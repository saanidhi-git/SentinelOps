"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from api.middleware.error_handler import register_error_handlers
from api.routes import health, incidents
from core.config import Settings, get_settings
from core.logging import configure_logging
from db.models import Base
from db.session import create_engine, create_session_factory
from fastapi import FastAPI


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings)
        engine = create_engine(settings.sqlalchemy_url)
        app.state.session_factory = create_session_factory(engine)
        try:
            # Production tables come from migrations, never from application startup.
            if settings.app_env != "production":
                async with engine.begin() as connection:
                    await connection.run_sync(Base.metadata.create_all)
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title=settings.project_name, version="0.1.0", lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(incidents.router)
    return app


app = create_app()
