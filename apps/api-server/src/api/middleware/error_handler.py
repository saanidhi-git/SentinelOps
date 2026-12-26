"""Return every application error in one JSON shape."""

import structlog
from core.exceptions import SentinelOpsError
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = structlog.get_logger(__name__)


def _body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


async def handle_known_error(request: Request, exc: SentinelOpsError) -> JSONResponse:
    logger.warning("request_failed", code=exc.code, path=request.url.path)
    return JSONResponse(
        _body(exc.code, exc.message), status_code=exc.status_code, headers=exc.headers
    )


async def handle_invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    # The rejected value is left out on purpose: it may be a password.
    fields = [
        {"field": ".".join(str(part) for part in error["loc"]), "message": error["msg"]}
        for error in exc.errors()
    ]
    body = _body("invalid_request", "Some fields are invalid")
    body["error"]["fields"] = fields
    return JSONResponse(body, status_code=422)


async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    # Details go to the log only, so internals never reach the client.
    logger.error("unhandled_error", path=request.url.path, exc_info=exc)
    return JSONResponse(_body("internal_error", "Internal server error"), status_code=500)


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(SentinelOpsError, handle_known_error)
    app.add_exception_handler(RequestValidationError, handle_invalid_request)
    app.add_exception_handler(Exception, handle_unexpected_error)
