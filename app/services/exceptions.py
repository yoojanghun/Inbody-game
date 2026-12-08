class AppError(Exception):
    """Base application error carrying a machine-readable error code."""

    default_code = "APP_ERROR"

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code or self.default_code


class ValidationError(AppError):
    """Raised when user input violates domain or API validation rules."""

    default_code = "VALIDATION_ERROR"


class NotFoundError(AppError):
    """Raised when a required entity does not exist."""

    default_code = "NOT_FOUND"


class ConflictError(AppError):
    """Raised on resource or state conflict (HTTP 409)."""

    default_code = "CONFLICT"


class ConcurrentUpdateError(ConflictError):
    """Raised on optimistic locking version conflict."""

    default_code = "CONCURRENT_UPDATE"


class DuplicateActionError(ConflictError):
    """Raised when an idempotent/once-per-day action is repeated."""

    default_code = "DUPLICATE_ACTION"


class AuthError(AppError):
    """Raised on missing, invalid, or expired authentication."""

    default_code = "AUTH_ERROR"


class ForbiddenError(AppError):
    """Raised when accessing a forbidden resource."""

    default_code = "FORBIDDEN"
