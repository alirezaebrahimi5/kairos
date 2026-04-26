from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from app.application.notes.dto import NoteDTO
from app.application.shared.pagination import Page, Paginated
from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.trash.use_cases import trash_note
from app.domain.notes.entities import Note
from app.domain.notes.errors import NoteNotFoundError
from app.domain.shared.ids import resolve_id
from app.domain.spaces.errors import SpaceNotFoundError


@dataclass(frozen=True)
class CreateNoteCommand:
    space_id: UUID
    title: str
    body: str = ""
    tags: list[str] = field(default_factory=list)
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateNoteCommand:
    note_id: UUID
    title: str | None = None
    body: str | None = None
    tags: list[str] | None = None
    pinned: bool | None = None
    if_match: str | None = None


class CreateNote:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: CreateNoteCommand) -> NoteDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            note_id = resolve_id(command.id)
            existing = await uow.notes.get(note_id)
            if existing is not None:
                return NoteDTO.from_entity(existing)
            note = Note.create(
                id=note_id,
                space_id=command.space_id,
                title=command.title,
                body=command.body,
                tags=list(command.tags),
            )
            await uow.notes.add(note)
            await uow.commit()
            return NoteDTO.from_entity(note)


class UpdateNote:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: UpdateNoteCommand) -> NoteDTO:
        async with self._uow_factory() as uow:
            note = await uow.notes.get(command.note_id)
            if note is None:
                raise NoteNotFoundError("Note was not found.")
            ensure_unmodified(command.if_match, note.updated_at)
            note.edit(
                title=command.title,
                body=command.body,
                tags=command.tags,
                pinned=command.pinned,
            )
            await uow.notes.update(note)
            await uow.commit()
            return NoteDTO.from_entity(note)


class DeleteNote:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, note_id: UUID) -> None:
        async with self._uow_factory() as uow:
            note = await uow.notes.get(note_id)
            if note is None:
                raise NoteNotFoundError("Note was not found.")
            await trash_note(uow, note.space_id, note)
            await uow.notes.delete(note_id)
            await uow.commit()


class ListNotes:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(
        self,
        *,
        space_id: UUID,
        search: str | None = None,
        tag: str | None = None,
        page: Page | None = None,
    ) -> Paginated[NoteDTO]:
        page = page or Page()
        async with self._uow_factory() as uow:
            notes, total = await uow.notes.list_for_space(
                space_id,
                search=search,
                tag=tag,
                limit=page.limit,
                offset=page.offset,
            )
            return Paginated(
                items=[NoteDTO.from_entity(n) for n in notes],
                total=total,
                page=page,
            )


class GetNote:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, note_id: UUID) -> NoteDTO:
        async with self._uow_factory() as uow:
            note = await uow.notes.get(note_id)
            if note is None:
                raise NoteNotFoundError("Note was not found.")
            return NoteDTO.from_entity(note)
