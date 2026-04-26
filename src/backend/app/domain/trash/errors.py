from __future__ import annotations

from app.domain.shared.errors import NotFoundError, ValidationError


class TrashItemNotFoundError(NotFoundError):
    code = "TRASH_ITEM_NOT_FOUND"


class UnknownTrashKindError(ValidationError):
    code = "UNKNOWN_TRASH_KIND"
