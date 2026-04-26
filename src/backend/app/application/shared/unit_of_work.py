"""Generic Unit of Work port.

Each use case that mutates state opens a Unit of Work, performs its
operations through repositories, and commits. Infrastructure provides
the concrete implementation; the application layer only depends on this
protocol.
"""

from __future__ import annotations

from typing import Protocol, Self

from app.application.auth.ports import SessionRepository, UserRepository
from app.application.calendar.ports import EventRepository
from app.application.docs.ports import DocRepository
from app.application.drive.ports import DriveRepository
from app.application.mail.ports import MailRepository
from app.application.notes.ports import NoteRepository
from app.application.objects.ports import ObjectRecordRepository, ObjectTypeRepository
from app.application.sheets.ports import SheetRepository
from app.application.slides.ports import SlideDeckRepository
from app.application.spaces.ports import SpaceRepository
from app.application.trash.ports import TrashRepository


class UnitOfWork(Protocol):
    spaces: SpaceRepository
    docs: DocRepository
    notes: NoteRepository
    events: EventRepository
    drive: DriveRepository
    mail: MailRepository
    sheets: SheetRepository
    decks: SlideDeckRepository
    trash: TrashRepository
    users: UserRepository
    sessions: SessionRepository
    object_types: ObjectTypeRepository
    object_records: ObjectRecordRepository

    async def __aenter__(self) -> Self: ...
    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None: ...

    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...


class UnitOfWorkFactory(Protocol):
    def __call__(self) -> UnitOfWork: ...
