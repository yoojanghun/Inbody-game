class AppError(Exception):
    """Base application error."""


class ValidationError(AppError):
    """Raised when user input violates domain or API validation rules."""


class NotFoundError(AppError):
    """Raised when a required entity does not exist."""


class ConcurrentUpdateError(AppError):
    """Raised on optimistic locking version conflict."""


class DuplicateActionError(AppError):
    """Raised when an idempotent/once-per-day action is repeated."""
