from app.domain.shared.errors import NotFoundError, ValidationError


class NoteNotFoundError(NotFoundError):
    code = "NOTE_NOT_FOUND"


class InvalidNoteTitleError(ValidationError):
    code = "INVALID_NOTE_TITLE"
