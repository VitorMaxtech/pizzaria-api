"""Errors that carry their own HTTP status, so the web layer stays thin.

DEVNOTE 06: business code raises these; the HTTP layer turns them into
{"error": {"code": ..., "message": ...}} with the right status code.
"""


class AppError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class BadRequest(AppError):
    status = 400
    code = "bad_request"


class Unauthorized(AppError):
    status = 401
    code = "unauthorized"


class NotFound(AppError):
    status = 404
    code = "not_found"


class Conflict(AppError):
    status = 409
    code = "conflict"


class PayloadTooLarge(AppError):
    status = 413
    code = "payload_too_large"


class ValidationError(AppError):
    status = 422
    code = "validation_error"
