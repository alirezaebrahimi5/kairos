from app.domain.shared.errors import NotFoundError, ValidationError


class MailNotFoundError(NotFoundError):
    code = "MAIL_NOT_FOUND"


class InvalidMailFolderError(ValidationError):
    code = "INVALID_MAIL_FOLDER"


class InvalidMailRecipientError(ValidationError):
    code = "INVALID_MAIL_RECIPIENT"
