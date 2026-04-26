from app.domain.shared.errors import ConflictError, NotFoundError, ValidationError


class DriveItemNotFoundError(NotFoundError):
    code = "DRIVE_ITEM_NOT_FOUND"


class InvalidDriveNameError(ValidationError):
    code = "INVALID_DRIVE_NAME"


class InvalidDriveParentError(ConflictError):
    code = "INVALID_DRIVE_PARENT"


class DriveItemIsNotFileError(ConflictError):
    code = "DRIVE_ITEM_NOT_FILE"
