"""Errors the application raises on purpose. The API layer maps them to HTTP responses."""


class SentinelOpsError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(SentinelOpsError):
    status_code = 404
    code = "not_found"


class InvalidTransitionError(SentinelOpsError):
    status_code = 409
    code = "invalid_transition"
