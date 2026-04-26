"""Auth-specific domain errors."""

from __future__ import annotations

from app.domain.shared.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationError,
)


class InvalidEmailError(ValidationError):
    code = "AUTH_INVALID_EMAIL"


class WeakPasswordError(ValidationError):
    code = "AUTH_WEAK_PASSWORD"


class EmailAlreadyRegisteredError(ConflictError):
    code = "AUTH_EMAIL_ALREADY_REGISTERED"


class InvalidCredentialsError(ForbiddenError):
    code = "AUTH_INVALID_CREDENTIALS"


class UserNotFoundError(NotFoundError):
    code = "AUTH_USER_NOT_FOUND"


class NotAuthenticatedError(ForbiddenError):
    code = "AUTH_REQUIRED"


class SessionExpiredError(ForbiddenError):
    code = "AUTH_SESSION_EXPIRED"


class RegistrationDisabledError(ForbiddenError):
    code = "AUTH_REGISTRATION_DISABLED"
