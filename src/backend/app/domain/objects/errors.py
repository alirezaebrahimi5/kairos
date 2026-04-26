from __future__ import annotations

from app.domain.shared.errors import NotFoundError


class ObjectTypeNotFoundError(NotFoundError):
    code = "OBJECT_TYPE_NOT_FOUND"


class ObjectRecordNotFoundError(NotFoundError):
    code = "OBJECT_RECORD_NOT_FOUND"
