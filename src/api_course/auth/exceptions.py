from api_course.exceptions import AppError, ConflictError, PermissionDeniedError


class AuthenticationError(AppError):
    status_code = 401

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.headers = {"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"}


class InvalidCredentialsError(AuthenticationError):
    error_code = "INVALID_CREDENTIALS"

    def __init__(self) -> None:
        super().__init__("Invalid email or password.")


class InvalidAccessTokenError(AuthenticationError):
    error_code = "INVALID_ACCESS_TOKEN"

    def __init__(self) -> None:
        super().__init__("A valid Bearer access token is required.")


class InvalidRefreshSessionError(AuthenticationError):
    error_code = "INVALID_REFRESH_SESSION"

    def __init__(self) -> None:
        super().__init__("Sign in again to restore your session.")


class DuplicateEmailError(ConflictError):
    error_code = "DUPLICATE_EMAIL"

    def __init__(self) -> None:
        super().__init__("An account with this email already exists.")


class InvalidSessionRequestError(PermissionDeniedError):
    error_code = "INVALID_SESSION_REQUEST"

    def __init__(self) -> None:
        super().__init__(
            "The session request requires the CSRF protection header and a trusted origin."
        )
