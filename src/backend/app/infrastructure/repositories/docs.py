from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.docs.ports import DocRepository
from app.domain.docs.entities import Doc
from app.infrastructure.db.models import DocRow
from app.infrastructure.search import SearchIndex


class SqlAlchemyDocRepository(DocRepository):
    KIND = "doc"

    def __init__(self, session: AsyncSession, search_index: SearchIndex | None = None) -> None:
        self._session = session
        self._index = search_index

    @staticmethod
    def _to_domain(row: DocRow) -> Doc:
        return Doc(
            id=row.id,
            space_id=row.space_id,
            title=row.title,
            content=row.content,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, doc: Doc) -> None:
        self._session.add(
            DocRow(
                id=doc.id,
                space_id=doc.space_id,
                title=doc.title,
                content=doc.content,
                created_at=doc.created_at,
                updated_at=doc.updated_at,
            )
        )
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=doc.id,
                space_id=doc.space_id,
                title=doc.title,
                body=doc.content,
            )

    async def get(self, doc_id: UUID) -> Doc | None:
        row = await self._session.get(DocRow, doc_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_space(
        self,
        space_id: UUID,
        *,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Doc], int]:
        base_stmt = select(DocRow).where(DocRow.space_id == space_id)
        if search:
            pattern = f"%{search.lower()}%"
            base_stmt = base_stmt.where(
                or_(func.lower(DocRow.title).like(pattern), func.lower(DocRow.content).like(pattern))
            )
        total = await self._session.scalar(
            select(func.count()).select_from(base_stmt.subquery())
        ) or 0
        rows = (
            await self._session.scalars(
                base_stmt.order_by(DocRow.updated_at.desc()).limit(limit).offset(offset)
            )
        ).all()
        return [self._to_domain(r) for r in rows], int(total)

    async def update(self, doc: Doc) -> None:
        row = await self._session.get(DocRow, doc.id)
        if row is None:
            return
        row.title = doc.title
        row.content = doc.content
        row.updated_at = doc.updated_at
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=doc.id,
                space_id=doc.space_id,
                title=doc.title,
                body=doc.content,
            )

    async def delete(self, doc_id: UUID) -> None:
        row = await self._session.get(DocRow, doc_id)
        if row is not None:
            await self._session.delete(row)
        if self._index:
            await self._index.delete(kind=self.KIND, entity_id=doc_id)
