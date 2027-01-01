"""FastAPI application entry point."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from api.dependencies import limit_requests
from api.middleware.error_handler import register_error_handlers
from api.routes import approvals, audit, auth, health, incidents, investigations, reviews
from core.config import Settings, get_settings
from core.logging import configure_logging
from core.metrics import add_metrics
from core.rate_limit import RateLimiter
from db.models import Base
from db.session import create_engine, create_session_factory
from execution.webhook import open_executor
from fastapi import Depends, FastAPI
from orchestration.dispatch import open_dispatcher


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
            async with (
                open_dispatcher(settings, app.state.session_factory) as dispatcher,
                open_executor(settings) as executor,
            ):
                app.state.dispatcher = dispatcher
                app.state.executor = executor
                yield
        finally:
            await engine.dispose()

    app = FastAPI(title=settings.project_name, version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.api_limiter = RateLimiter(settings.api_rate_limit)
    app.state.login_limiter = RateLimiter(settings.login_rate_limit)
    register_error_handlers(app)
    add_metrics(app)
    app.include_router(health.router)
    # Health checks stay unlimited so monitoring never gets blocked.
    for module in (auth, incidents, investigations, approvals, reviews, audit):
        app.include_router(module.router, dependencies=[Depends(limit_requests)])
    return app


app = create_app()
