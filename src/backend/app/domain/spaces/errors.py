from __future__ import annotations

from app.domain.shared.errors import ConflictError, NotFoundError, ValidationError


class SpaceNotFoundError(NotFoundError):
    code = "SPACE_NOT_FOUND"


class LastSpaceDeletionForbiddenError(ConflictError):
    code = "LAST_SPACE_DELETION_FORBIDDEN"


class InvalidSpaceNameError(ValidationError):
    code = "INVALID_SPACE_NAME"
