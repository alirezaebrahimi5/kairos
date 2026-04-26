"""Shared domain errors.

The base classes here let every bounded context raise errors that the
interface layer can translate into consistent HTTP / MCP responses
without leaking internal details.
"""

from __future__ import annotations


class DomainError(Exception):
    """Root of every business-rule violation raised by the domain layer."""

    code: str = "DOMAIN_ERROR"

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(DomainError):
    code = "NOT_FOUND"


class ConflictError(DomainError):
    code = "CONFLICT"


class ValidationError(DomainError):
    code = "VALIDATION_ERROR"


class ForbiddenError(DomainError):
    code = "FORBIDDEN"


class StaleWriteError(ConflictError):
    """Raised when an ``If-Match`` / ETag precondition fails on write.

    This is the mechanism the API layer uses to surface "somebody else
    (or another tab) edited this while you were editing" to the client.
    It inherits from ``ConflictError`` so it maps to ``409 Conflict``.
    """

    code = "STALE_WRITE"
