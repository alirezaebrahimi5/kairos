"""SQLAlchemy-backed Unit of Work.

Opens a fresh ``AsyncSession`` per use-case call, wires all repositories
that the application layer expects, and commits or rolls back in one
place.
"""

from __future__ import annotations

from types import TracebackType
from typing import Self

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.application.shared.unit_of_work import UnitOfWork
from app.infrastructure.db.session import get_session_factory
from app.infrastructure.repositories.auth import (
    SqlAlchemySessionRepository,
    SqlAlchemyUserRepository,
)
from app.infrastructure.repositories.calendar import SqlAlchemyEventRepository
from app.infrastructure.repositories.docs import SqlAlchemyDocRepository
from app.infrastructure.repositories.drive import SqlAlchemyDriveRepository
from app.infrastructure.repositories.mail import SqlAlchemyMailRepository
from app.infrastructure.repositories.notes import SqlAlchemyNoteRepository
from app.infrastructure.repositories.objects import (
    SqlAlchemyObjectRecordRepository,
    SqlAlchemyObjectTypeRepository,
)
from app.infrastructure.repositories.sheets import SqlAlchemySheetRepository
from app.infrastructure.repositories.slides import SqlAlchemySlideDeckRepository
from app.infrastructure.repositories.spaces import SqlAlchemySpaceRepository
from app.infrastructure.repositories.trash import SqlAlchemyTrashRepository
from app.infrastructure.search import SearchIndex


class SqlAlchemyUnitOfWork(UnitOfWork):
    def __init__(self, session_factory: async_sessionmaker[AsyncSession] | None = None) -> None:
        self._factory = session_factory or get_session_factory()
        self._session: AsyncSession | None = None

    async def __aenter__(self) -> Self:
        self._session = self._factory()
        session = self._session
        index = SearchIndex(session)
        self.spaces = SqlAlchemySpaceRepository(session)
        self.docs = SqlAlchemyDocRepository(session, search_index=index)
        self.notes = SqlAlchemyNoteRepository(session, search_index=index)
        self.events = SqlAlchemyEventRepository(session, search_index=index)
        self.drive = SqlAlchemyDriveRepository(session, search_index=index)
        self.mail = SqlAlchemyMailRepository(session, search_index=index)
        self.sheets = SqlAlchemySheetRepository(session, search_index=index)
        self.decks = SqlAlchemySlideDeckRepository(session, search_index=index)
        self.trash = SqlAlchemyTrashRepository(session)
        self.users = SqlAlchemyUserRepository(session)
        self.sessions = SqlAlchemySessionRepository(session)
        self.object_types = SqlAlchemyObjectTypeRepository(session)
        self.object_records = SqlAlchemyObjectRecordRepository(session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        assert self._session is not None
        try:
            if exc is not None:
                await self._session.rollback()
        finally:
            await self._session.close()
            self._session = None

    async def commit(self) -> None:
        assert self._session is not None
        await self._session.commit()

    async def rollback(self) -> None:
        assert self._session is not None
        await self._session.rollback()


def sqlalchemy_uow_factory() -> SqlAlchemyUnitOfWork:
    return SqlAlchemyUnitOfWork()
