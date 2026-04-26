from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.drive.ports import DriveRepository
from app.domain.drive.entities import DriveItem, DriveKind
from app.infrastructure.db.models import DriveRow
from app.infrastructure.search import SearchIndex


class SqlAlchemyDriveRepository(DriveRepository):
    KIND = "drive"

    def __init__(self, session: AsyncSession, search_index: SearchIndex | None = None) -> None:
        self._session = session
        self._index = search_index

    @staticmethod
    def _to_domain(row: DriveRow) -> DriveItem:
        return DriveItem(
            id=row.id,
            space_id=row.space_id,
            parent_id=row.parent_id,
            kind=DriveKind(row.kind),
            name=row.name,
            mime_type=row.mime_type,
            content=row.content,
            storage_key=row.storage_key,
            size_bytes=row.size_bytes,
            checksum_sha256=row.checksum_sha256,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, item: DriveItem) -> None:
        self._session.add(
            DriveRow(
                id=item.id,
                space_id=item.space_id,
                parent_id=item.parent_id,
                kind=item.kind.value,
                name=item.name,
                mime_type=item.mime_type,
                content=item.content,
                storage_key=item.storage_key,
                size_bytes=item.size_bytes,
                checksum_sha256=item.checksum_sha256,
                created_at=item.created_at,
                updated_at=item.updated_at,
            )
        )
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=item.id,
                space_id=item.space_id,
                title=item.name,
                body=item.content or "",
            )

    async def get(self, item_id: UUID) -> DriveItem | None:
        row = await self._session.get(DriveRow, item_id)
        return self._to_domain(row) if row is not None else None

    async def list_children(self, space_id: UUID, parent_id: UUID | None) -> list[DriveItem]:
        stmt = select(DriveRow).where(DriveRow.space_id == space_id)
        if parent_id is None:
            stmt = stmt.where(DriveRow.parent_id.is_(None))
        else:
            stmt = stmt.where(DriveRow.parent_id == parent_id)
        stmt = stmt.order_by(DriveRow.kind.desc(), DriveRow.name)
        rows = (await self._session.scalars(stmt)).all()
        return [self._to_domain(r) for r in rows]

    async def list_for_space(self, space_id: UUID) -> list[DriveItem]:
        rows = (
            await self._session.scalars(select(DriveRow).where(DriveRow.space_id == space_id))
        ).all()
        return [self._to_domain(r) for r in rows]

    async def update(self, item: DriveItem) -> None:
        row = await self._session.get(DriveRow, item.id)
        if row is None:
            return
        row.parent_id = item.parent_id
        row.name = item.name
        row.mime_type = item.mime_type
        row.content = item.content
        row.storage_key = item.storage_key
        row.size_bytes = item.size_bytes
        row.checksum_sha256 = item.checksum_sha256
        row.updated_at = item.updated_at
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=item.id,
                space_id=item.space_id,
                title=item.name,
                body=item.content or "",
            )

    async def delete_tree(self, item_id: UUID) -> None:
        deleted_ids: list[UUID] = []

        async def _delete(cur_id: UUID) -> None:
            children = (
                await self._session.scalars(select(DriveRow).where(DriveRow.parent_id == cur_id))
            ).all()
            for child in children:
                await _delete(child.id)
            row = await self._session.get(DriveRow, cur_id)
            if row is not None:
                deleted_ids.append(cur_id)
                await self._session.delete(row)

        await _delete(item_id)
        if self._index and deleted_ids:
            await self._index.delete_many(kind=self.KIND, entity_ids=deleted_ids)
