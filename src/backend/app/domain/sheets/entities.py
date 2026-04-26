from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from app.domain.sheets.errors import InvalidSheetCellError, InvalidSheetShapeError

MAX_ROWS = 1000
MAX_COLS = 100


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Sheet:
    id: UUID
    space_id: UUID
    title: str
    rows: int
    cols: int
    cells: dict[str, str] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def __post_init__(self) -> None:
        self._validate_shape(self.rows, self.cols)

    @staticmethod
    def _validate_shape(rows: int, cols: int) -> None:
        if rows < 1 or cols < 1:
            raise InvalidSheetShapeError("A sheet must have at least 1 row and 1 column.")
        if rows > MAX_ROWS or cols > MAX_COLS:
            raise InvalidSheetShapeError(
                f"A sheet must have at most {MAX_ROWS} rows and {MAX_COLS} columns.",
                details={"max_rows": MAX_ROWS, "max_cols": MAX_COLS},
            )

    @staticmethod
    def _parse_cell_key(key: str) -> tuple[int, int]:
        try:
            r_str, c_str = key.split(":", 1)
            return int(r_str), int(c_str)
        except (ValueError, AttributeError) as exc:
            raise InvalidSheetCellError(f"Cell key must look like 'row:col' (got {key!r}).") from exc

    def rename(self, title: str) -> None:
        self.title = title.strip() or "Untitled sheet"
        self.updated_at = _utcnow()

    def resize(self, *, rows: int, cols: int) -> None:
        self._validate_shape(rows, cols)
        self.rows = rows
        self.cols = cols
        self.cells = {
            key: value
            for key, value in self.cells.items()
            if all(0 <= n < limit for n, limit in zip(self._parse_cell_key(key), (rows, cols), strict=False))
        }
        self.updated_at = _utcnow()

    def set_cell(self, *, row: int, col: int, value: str) -> None:
        if not (0 <= row < self.rows and 0 <= col < self.cols):
            raise InvalidSheetCellError("Cell is outside sheet bounds.")
        key = f"{row}:{col}"
        if value == "":
            self.cells.pop(key, None)
        else:
            self.cells[key] = value
        self.updated_at = _utcnow()

    def bulk_set(self, entries: dict[str, str]) -> None:
        for key, value in entries.items():
            r, c = self._parse_cell_key(key)
            self.set_cell(row=r, col=c, value=value)

    @classmethod
    def create(
        cls,
        *,
        id: UUID,
        space_id: UUID,
        title: str,
        rows: int = 12,
        cols: int = 6,
    ) -> "Sheet":
        sheet = cls(id=id, space_id=space_id, title="Untitled sheet", rows=rows, cols=cols)
        sheet.rename(title)
        return sheet
