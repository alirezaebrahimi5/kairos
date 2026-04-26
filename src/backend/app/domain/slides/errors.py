from app.domain.shared.errors import NotFoundError, ValidationError


class DeckNotFoundError(NotFoundError):
    code = "DECK_NOT_FOUND"


class SlideNotFoundError(NotFoundError):
    code = "SLIDE_NOT_FOUND"


class InvalidDeckTitleError(ValidationError):
    code = "INVALID_DECK_TITLE"
