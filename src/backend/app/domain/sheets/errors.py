from app.domain.shared.errors import NotFoundError, ValidationError


class SheetNotFoundError(NotFoundError):
    code = "SHEET_NOT_FOUND"


class InvalidSheetShapeError(ValidationError):
    code = "INVALID_SHEET_SHAPE"


class InvalidSheetCellError(ValidationError):
    code = "INVALID_SHEET_CELL"
