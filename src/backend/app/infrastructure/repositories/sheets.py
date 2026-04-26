from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.sheets.ports import SheetRepository
from app.domain.sheets.entities import Sheet
from app.infrastructure.db.models import SheetRow
from app.infrastructure.search import SearchIndex


class SqlAlchemySheetRepository(SheetRepository):
    KIND = "sheet"

    def __init__(self, session: AsyncSession, search_index: SearchIndex | None = None) -> None:
        self._session = session
        self._index = search_index

    def _index_body(self, sheet: Sheet) -> str:
        return " ".join(str(v) for v in sheet.cells.values() if v)

    @staticmethod
    def _to_domain(row: SheetRow) -> Sheet:
        return Sheet(
            id=row.id,
            space_id=row.space_id,
            title=row.title,
            rows=row.rows,
            cols=row.cols,
            cells=dict(row.cells or {}),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, sheet: Sheet) -> None:
        self._session.add(
            SheetRow(
                id=sheet.id,
                space_id=sheet.space_id,
                title=sheet.title,
                rows=sheet.rows,
                cols=sheet.cols,
                cells=dict(sheet.cells),
                created_at=sheet.created_at,
                updated_at=sheet.updated_at,
            )
        )
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=sheet.id,
                space_id=sheet.space_id,
                title=sheet.title,
                body=self._index_body(sheet),
            )

    async def get(self, sheet_id: UUID) -> Sheet | None:
        row = await self._session.get(SheetRow, sheet_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_space(self, space_id: UUID) -> list[Sheet]:
        rows = (
            await self._session.scalars(
                select(SheetRow)
                .where(SheetRow.space_id == space_id)
                .order_by(SheetRow.updated_at.desc())
            )
        ).all()
        return [self._to_domain(r) for r in rows]

    async def update(self, sheet: Sheet) -> None:
        row = await self._session.get(SheetRow, sheet.id)
        if row is None:
            return
        row.title = sheet.title
        row.rows = sheet.rows
        row.cols = sheet.cols
        row.cells = dict(sheet.cells)
        row.updated_at = sheet.updated_at
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=sheet.id,
                space_id=sheet.space_id,
                title=sheet.title,
                body=self._index_body(sheet),
            )

    async def delete(self, sheet_id: UUID) -> None:
        row = await self._session.get(SheetRow, sheet_id)
        if row is not None:
            await self._session.delete(row)
        if self._index:
            await self._index.delete(kind=self.KIND, entity_id=sheet_id)
