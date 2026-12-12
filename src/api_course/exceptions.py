class AppError(Exception):
    """Base exception for all domain errors across the entire app."""

    status_code: int = 400
    error_code: str = "APP_ERROR"
    headers: dict[str, str] | None = None

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class NotFoundError(AppError):
    status_code = 404
    error_code = "NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    error_code = "CONFLICT"


class PermissionDeniedError(AppError):
    status_code = 403
    error_code = "PERMISSION_DENIED"
