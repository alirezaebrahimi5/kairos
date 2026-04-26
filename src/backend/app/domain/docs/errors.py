from app.domain.shared.errors import NotFoundError, ValidationError


class DocNotFoundError(NotFoundError):
    code = "DOC_NOT_FOUND"


class InvalidDocTitleError(ValidationError):
    code = "INVALID_DOC_TITLE"
