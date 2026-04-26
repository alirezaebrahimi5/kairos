from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.sheets.entities import Sheet


@dataclass(frozen=True)
class SheetDTO:
    id: UUID
    space_id: UUID
    title: str
    rows: int
    cols: int
    cells: dict[str, str]
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, sheet: Sheet) -> "SheetDTO":
        return cls(
            id=sheet.id,
            space_id=sheet.space_id,
            title=sheet.title,
            rows=sheet.rows,
            cols=sheet.cols,
            cells=dict(sheet.cells),
            created_at=sheet.created_at,
            updated_at=sheet.updated_at,
        )
