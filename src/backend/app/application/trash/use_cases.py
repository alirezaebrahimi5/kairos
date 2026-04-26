"""Trash read/restore/purge use cases.

These are the only use cases that write *into* the trash directly via
``MoveToTrash``; every other bounded context (docs, notes, events,
drive, sheets, decks) calls ``MoveToTrash`` from its ``Delete*`` use
case so delete semantics flip from hard-delete to soft-delete without
changing any public API shape.

Restore has a per-kind dispatch table: deserialize the JSON snapshot
back into a domain entity and re-insert via the original repository.
For drive items whose parent folder is still missing (e.g. parent was
also trashed and hasn't been restored yet) we re-parent to the root so
the FK constraint holds and users can see the item again.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.trash.dto import TrashedItemDTO
from app.application.trash.serialize import (
    dump_deck,
    dump_doc,
    dump_drive,
    dump_event,
    dump_note,
    dump_sheet,
    load_deck,
    load_doc,
    load_drive,
    load_event,
    load_note,
    load_sheet,
)
from app.domain.shared.errors import ValidationError
from app.domain.shared.ids import new_id
from app.domain.spaces.errors import SpaceNotFoundError
from app.domain.trash.entities import TrashedItem, TrashKind
from app.domain.trash.errors import TrashItemNotFoundError, UnknownTrashKindError


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class EntityAlreadyExistsError(ValidationError):
    code = "ENTITY_ALREADY_EXISTS"


# ───── Move-to-trash helpers (called from other Delete* use cases) ────


async def trash_doc(uow, space_id: UUID, doc) -> None:  # type: ignore[no-untyped-def]
    await uow.trash.add(
        TrashedItem(
            id=new_id(),
            space_id=space_id,
            kind=TrashKind.DOC,
            entity_id=doc.id,
            title=doc.title or "Untitled",
            payload=dump_doc(doc),
            deleted_at=_utcnow(),
        )
    )


async def trash_note(uow, space_id: UUID, note) -> None:  # type: ignore[no-untyped-def]
    await uow.trash.add(
        TrashedItem(
            id=new_id(),
            space_id=space_id,
            kind=TrashKind.NOTE,
            entity_id=note.id,
            title=note.title or "Untitled note",
            payload=dump_note(note),
            deleted_at=_utcnow(),
        )
    )


async def trash_event(uow, space_id: UUID, event) -> None:  # type: ignore[no-untyped-def]
    await uow.trash.add(
        TrashedItem(
            id=new_id(),
            space_id=space_id,
            kind=TrashKind.EVENT,
            entity_id=event.id,
            title=event.title or "Untitled event",
            payload=dump_event(event),
            deleted_at=_utcnow(),
        )
    )


async def trash_drive(uow, space_id: UUID, item) -> None:  # type: ignore[no-untyped-def]
    await uow.trash.add(
        TrashedItem(
            id=new_id(),
            space_id=space_id,
            kind=TrashKind.DRIVE,
            entity_id=item.id,
            title=item.name or "Untitled",
            payload=dump_drive(item),
            deleted_at=_utcnow(),
        )
    )


async def trash_sheet(uow, space_id: UUID, sheet) -> None:  # type: ignore[no-untyped-def]
    await uow.trash.add(
        TrashedItem(
            id=new_id(),
            space_id=space_id,
            kind=TrashKind.SHEET,
            entity_id=sheet.id,
            title=sheet.title or "Untitled sheet",
            payload=dump_sheet(sheet),
            deleted_at=_utcnow(),
        )
    )


async def trash_deck(uow, space_id: UUID, deck) -> None:  # type: ignore[no-untyped-def]
    await uow.trash.add(
        TrashedItem(
            id=new_id(),
            space_id=space_id,
            kind=TrashKind.DECK,
            entity_id=deck.id,
            title=deck.title or "Untitled deck",
            payload=dump_deck(deck),
            deleted_at=_utcnow(),
        )
    )


# ───── Public use cases ────────────────────────────────────────────


@dataclass(frozen=True)
class ListTrashQuery:
    space_id: UUID


class ListTrash:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, query: ListTrashQuery) -> list[TrashedItemDTO]:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(query.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            items = await uow.trash.list_for_space(query.space_id)
            return [TrashedItemDTO.from_entity(i) for i in items]


class PurgeTrashItem:
    """Permanently delete a single trash row (no recovery)."""

    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, trash_id: UUID) -> None:
        async with self._uow_factory() as uow:
            item = await uow.trash.get(trash_id)
            if item is None:
                raise TrashItemNotFoundError("Trash item was not found.")
            await uow.trash.delete(trash_id)
            await uow.commit()


@dataclass(frozen=True)
class EmptyTrashCommand:
    space_id: UUID


class EmptyTrash:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: EmptyTrashCommand) -> int:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            count = await uow.trash.delete_for_space(command.space_id)
            await uow.commit()
            return count


class RestoreTrashItem:
    """Rehydrate a trash payload back into its original table."""

    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, trash_id: UUID) -> TrashedItemDTO:
        async with self._uow_factory() as uow:
            item = await uow.trash.get(trash_id)
            if item is None:
                raise TrashItemNotFoundError("Trash item was not found.")

            await _restore_entity(uow, item)
            await uow.trash.delete(item.id)
            await uow.commit()
            return TrashedItemDTO.from_entity(item)


async def _restore_entity(uow, item: TrashedItem) -> None:  # type: ignore[no-untyped-def]
    payload: dict[str, Any] = dict(item.payload)
    kind = item.kind

    if kind is TrashKind.DOC:
        doc = load_doc(payload)
        if await uow.docs.get(doc.id) is not None:
            raise EntityAlreadyExistsError(
                "An active document with this id already exists — cannot restore."
            )
        await uow.docs.add(doc)

    elif kind is TrashKind.NOTE:
        note = load_note(payload)
        if await uow.notes.get(note.id) is not None:
            raise EntityAlreadyExistsError(
                "An active note with this id already exists — cannot restore."
            )
        await uow.notes.add(note)

    elif kind is TrashKind.EVENT:
        event = load_event(payload)
        if await uow.events.get(event.id) is not None:
            raise EntityAlreadyExistsError(
                "An active event with this id already exists — cannot restore."
            )
        await uow.events.add(event)

    elif kind is TrashKind.DRIVE:
        drive_item = load_drive(payload)
        if await uow.drive.get(drive_item.id) is not None:
            raise EntityAlreadyExistsError(
                "An active drive item with this id already exists — cannot restore."
            )
        # If the original parent folder is gone (e.g. it was trashed and
        # hasn't been restored yet, or was purged), re-parent to root
        # rather than blow up on a FK constraint.
        if drive_item.parent_id is not None:
            parent = await uow.drive.get(drive_item.parent_id)
            if parent is None:
                drive_item.parent_id = None
        await uow.drive.add(drive_item)

    elif kind is TrashKind.SHEET:
        sheet = load_sheet(payload)
        if await uow.sheets.get(sheet.id) is not None:
            raise EntityAlreadyExistsError(
                "An active sheet with this id already exists — cannot restore."
            )
        await uow.sheets.add(sheet)

    elif kind is TrashKind.DECK:
        deck = load_deck(payload)
        if await uow.decks.get(deck.id) is not None:
            raise EntityAlreadyExistsError(
                "An active deck with this id already exists — cannot restore."
            )
        await uow.decks.add(deck)

    else:
        raise UnknownTrashKindError(f"Unknown trash kind: {kind!r}")
