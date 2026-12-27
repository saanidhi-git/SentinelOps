"""Errors the application raises on purpose. The API layer maps them to HTTP responses."""


class SentinelOpsError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message
        self.headers: dict[str, str] = {}


class NotFoundError(SentinelOpsError):
    status_code = 404
    code = "not_found"


class ConflictError(SentinelOpsError):
    status_code = 409
    code = "conflict"


class InvalidTransitionError(SentinelOpsError):
    status_code = 409
    code = "invalid_transition"


class ServiceUnavailableError(SentinelOpsError):
    status_code = 503
    code = "service_unavailable"


class AuthenticationError(SentinelOpsError):
    status_code = 401
    code = "not_authenticated"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.headers = {"WWW-Authenticate": "Bearer"}


class PermissionDeniedError(SentinelOpsError):
    status_code = 403
    code = "permission_denied"


class RateLimitError(SentinelOpsError):
    status_code = 429
    code = "rate_limited"

    def __init__(self, retry_after: int) -> None:
        super().__init__("Too many requests, try again later")
        self.headers = {"Retry-After": str(retry_after)}
