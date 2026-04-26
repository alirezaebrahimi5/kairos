from __future__ import annotations

from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.trash.ports import TrashRepository
from app.domain.trash.entities import TrashedItem, TrashKind
from app.infrastructure.db.models import TrashRow


class SqlAlchemyTrashRepository(TrashRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: TrashRow) -> TrashedItem:
        return TrashedItem(
            id=row.id,
            space_id=row.space_id,
            kind=TrashKind(row.kind),
            entity_id=row.entity_id,
            title=row.title,
            payload=dict(row.payload or {}),
            deleted_at=row.deleted_at,
        )

    async def add(self, item: TrashedItem) -> None:
        self._session.add(
            TrashRow(
                id=item.id,
                space_id=item.space_id,
                kind=item.kind.value,
                entity_id=item.entity_id,
                title=item.title,
                payload=dict(item.payload),
                deleted_at=item.deleted_at,
            )
        )

    async def get(self, trash_id: UUID) -> TrashedItem | None:
        row = await self._session.get(TrashRow, trash_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_space(self, space_id: UUID) -> list[TrashedItem]:
        rows = (
            await self._session.scalars(
                select(TrashRow)
                .where(TrashRow.space_id == space_id)
                .order_by(TrashRow.deleted_at.desc())
            )
        ).all()
        return [self._to_domain(r) for r in rows]

    async def delete(self, trash_id: UUID) -> None:
        row = await self._session.get(TrashRow, trash_id)
        if row is not None:
            await self._session.delete(row)

    async def delete_for_space(self, space_id: UUID) -> int:
        result = await self._session.execute(
            delete(TrashRow).where(TrashRow.space_id == space_id)
        )
        return int(result.rowcount or 0)
