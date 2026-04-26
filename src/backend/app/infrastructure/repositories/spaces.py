from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.spaces.ports import SpaceRepository
from app.domain.spaces.entities import Space
from app.infrastructure.db.models import SpaceRow


class SqlAlchemySpaceRepository(SpaceRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: SpaceRow) -> Space:
        return Space(
            id=row.id,
            name=row.name,
            emoji=row.emoji,
            color=row.color,
            owner_id=row.owner_id,
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    async def add(self, space: Space) -> None:
        self._session.add(
            SpaceRow(
                id=space.id,
                name=space.name,
                emoji=space.emoji,
                color=space.color,
                owner_id=space.owner_id,
                created_at=space.created_at,
                updated_at=space.updated_at,
            )
        )

    async def get(self, space_id: UUID) -> Space | None:
        row = await self._session.get(SpaceRow, space_id)
        return self._to_domain(row) if row is not None else None

    async def list_all(self) -> list[Space]:
        rows = (
            await self._session.scalars(select(SpaceRow).order_by(SpaceRow.created_at))
        ).all()
        return [self._to_domain(r) for r in rows]

    async def list_for_owner(self, owner_id: UUID) -> list[Space]:
        # Legacy rows (owner_id IS NULL) are returned alongside the caller's
        # own rows so an AUTH_ENABLED=false → true transition does not hide
        # pre-existing data. The migration in ``db/startup.py`` backfills
        # NULLs to the first user on next boot, after which this OR is a
        # no-op.
        rows = (
            await self._session.scalars(
                select(SpaceRow)
                .where(or_(SpaceRow.owner_id == owner_id, SpaceRow.owner_id.is_(None)))
                .order_by(SpaceRow.created_at)
            )
        ).all()
        return [self._to_domain(r) for r in rows]

    async def update(self, space: Space) -> None:
        row = await self._session.get(SpaceRow, space.id)
        if row is None:
            return
        row.name = space.name
        row.emoji = space.emoji
        row.color = space.color
        row.owner_id = space.owner_id
        row.updated_at = space.updated_at

    async def delete(self, space_id: UUID) -> None:
        row = await self._session.get(SpaceRow, space_id)
        if row is not None:
            await self._session.delete(row)

    async def count(self) -> int:
        result = await self._session.scalar(select(func.count()).select_from(SpaceRow))
        return int(result or 0)

    async def count_for_owner(self, owner_id: UUID) -> int:
        result = await self._session.scalar(
            select(func.count())
            .select_from(SpaceRow)
            .where(or_(SpaceRow.owner_id == owner_id, SpaceRow.owner_id.is_(None)))
        )
        return int(result or 0)
