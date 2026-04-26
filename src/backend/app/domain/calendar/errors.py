from app.domain.shared.errors import NotFoundError, ValidationError


class EventNotFoundError(NotFoundError):
    code = "EVENT_NOT_FOUND"


class InvalidEventTimeError(ValidationError):
    code = "INVALID_EVENT_TIME"


class InvalidEventTitleError(ValidationError):
    code = "INVALID_EVENT_TITLE"
