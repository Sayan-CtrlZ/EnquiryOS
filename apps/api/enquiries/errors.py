"""Domain errors shared across Module 02 API routes."""


class DomainError(Exception):
    """Base application exception mapped to standardized JSON error payloads."""

    status_code: int = 400
    code: str = "DOMAIN_ERROR"

    def __init__(self, message: str, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(DomainError):
    """Resource missing or outside tenant boundary (404)."""

    status_code = 404
    code = "NOT_FOUND"


class ConflictError(DomainError):
    """Optimistic lock failure or invalidated quote revision (409)."""

    status_code = 409
    code = "STALE_REVISION"


class DomainValidationError(DomainError):
    """Invalid state transition or business rule violation (422)."""

    status_code = 422
    code = "DOMAIN_VALIDATION_ERROR"


class UnauthorizedError(DomainError):
    """Missing, expired, or revoked authentication credentials (401)."""

    status_code = 401
    code = "UNAUTHORIZED"


class ForbiddenError(DomainError):
    """Caller lacks required role or workspace permission (403)."""

    status_code = 403
    code = "FORBIDDEN"
