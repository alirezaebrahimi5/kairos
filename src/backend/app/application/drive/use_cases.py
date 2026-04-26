from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.application.drive.dto import DriveItemDTO
from app.application.drive.ports import ObjectStore
from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.trash.use_cases import trash_drive
from app.domain.drive.entities import DriveItem, DriveKind
from app.domain.drive.errors import (
    DriveItemIsNotFileError,
    DriveItemNotFoundError,
    InvalidDriveParentError,
)
from app.domain.shared.ids import resolve_id
from app.domain.spaces.errors import SpaceNotFoundError


async def _ensure_parent_valid(uow, space_id: UUID, parent_id: UUID | None) -> None:  # type: ignore[no-untyped-def]
    if parent_id is None:
        return
    parent = await uow.drive.get(parent_id)
    if parent is None or parent.space_id != space_id or parent.kind is not DriveKind.FOLDER:
        raise InvalidDriveParentError("Parent must be an existing folder in the same space.")


@dataclass(frozen=True)
class CreateFolderCommand:
    space_id: UUID
    name: str
    parent_id: UUID | None = None
    id: UUID | None = None


@dataclass(frozen=True)
class CreateFileCommand:
    space_id: UUID
    name: str
    parent_id: UUID | None = None
    content: str = ""
    mime_type: str = "text/plain"
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateDriveItemCommand:
    item_id: UUID
    name: str | None = None
    parent_id: UUID | None = None
    move: bool = False
    content: str | None = None
    mime_type: str | None = None
    if_match: str | None = None


class CreateFolder:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: CreateFolderCommand) -> DriveItemDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            await _ensure_parent_valid(uow, command.space_id, command.parent_id)
            item_id = resolve_id(command.id)
            existing = await uow.drive.get(item_id)
            if existing is not None:
                return DriveItemDTO.from_entity(existing)
            item = DriveItem.new_folder(
                id=item_id,
                space_id=command.space_id,
                name=command.name,
                parent_id=command.parent_id,
            )
            await uow.drive.add(item)
            await uow.commit()
            return DriveItemDTO.from_entity(item)


class CreateFile:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: CreateFileCommand) -> DriveItemDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            await _ensure_parent_valid(uow, command.space_id, command.parent_id)
            item_id = resolve_id(command.id)
            existing = await uow.drive.get(item_id)
            if existing is not None:
                return DriveItemDTO.from_entity(existing, include_content=True)
            item = DriveItem.new_file(
                id=item_id,
                space_id=command.space_id,
                name=command.name,
                parent_id=command.parent_id,
                content=command.content,
                mime_type=command.mime_type,
            )
            await uow.drive.add(item)
            await uow.commit()
            return DriveItemDTO.from_entity(item, include_content=True)


class UpdateDriveItem:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: UpdateDriveItemCommand) -> DriveItemDTO:
        async with self._uow_factory() as uow:
            item = await uow.drive.get(command.item_id)
            if item is None:
                raise DriveItemNotFoundError("Drive item was not found.")
            ensure_unmodified(command.if_match, item.updated_at)
            if command.name is not None:
                item.rename(command.name)
            if command.move:
                if command.parent_id is not None:
                    await _ensure_parent_valid(uow, item.space_id, command.parent_id)
                item.move(command.parent_id)
            if command.content is not None or command.mime_type is not None:
                if item.kind is not DriveKind.FILE:
                    raise DriveItemIsNotFileError("Cannot write content to a folder.")
                item.write(
                    content=command.content if command.content is not None else item.content,
                    mime_type=command.mime_type,
                )
            await uow.drive.update(item)
            await uow.commit()
            return DriveItemDTO.from_entity(item, include_content=True)


@dataclass(frozen=True)
class UploadFileCommand:
    space_id: UUID
    name: str
    data: bytes
    mime_type: str
    parent_id: UUID | None = None
    id: UUID | None = None


class UploadDriveFile:
    """Persist file bytes to the configured ``ObjectStore`` and create a
    DriveItem row pointing at them.

    Idempotent on ``id`` — if the caller re-uploads the same id we just
    overwrite the blob and bump ``updated_at``. That pattern makes
    retrying mid-flight uploads safe.
    """

    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        object_store: ObjectStore,
    ) -> None:
        self._uow_factory = uow_factory
        self._store = object_store

    async def execute(self, command: UploadFileCommand) -> DriveItemDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            await _ensure_parent_valid(uow, command.space_id, command.parent_id)

            item_id = resolve_id(command.id)

            stored = await self._store.put(
                space_id=command.space_id,
                item_id=item_id,
                data=command.data,
                mime_type=command.mime_type,
                filename=command.name,
            )

            existing = await uow.drive.get(item_id)
            if existing is None:
                item = DriveItem.new_file(
                    id=item_id,
                    space_id=command.space_id,
                    name=command.name,
                    parent_id=command.parent_id,
                    mime_type=command.mime_type,
                )
                item.attach_object(
                    storage_key=stored.storage_key,
                    size_bytes=stored.size_bytes,
                    checksum_sha256=stored.checksum_sha256,
                    mime_type=stored.mime_type,
                )
                await uow.drive.add(item)
            else:
                if existing.kind is not DriveKind.FILE:
                    raise DriveItemIsNotFileError("Cannot upload bytes into a folder.")
                # Best-effort cleanup of the prior blob so we don't leak.
                if existing.storage_key and existing.storage_key != stored.storage_key:
                    await self._store.delete(existing.storage_key)
                existing.attach_object(
                    storage_key=stored.storage_key,
                    size_bytes=stored.size_bytes,
                    checksum_sha256=stored.checksum_sha256,
                    mime_type=stored.mime_type,
                )
                await uow.drive.update(existing)
                item = existing

            await uow.commit()
            return DriveItemDTO.from_entity(item, include_content=False)


class DeleteDriveItem:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        object_store: ObjectStore | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._store = object_store

    async def execute(self, item_id: UUID) -> None:
        async with self._uow_factory() as uow:
            root = await uow.drive.get(item_id)
            if root is None:
                raise DriveItemNotFoundError("Drive item was not found.")

            # Collect the entire subtree so each descendant gets its own
            # trash row. Without this, deleting a folder would silently
            # hard-delete the children (delete_tree cascades) and the
            # user couldn't restore them individually.
            all_items = await uow.drive.list_for_space(root.space_id)
            by_parent: dict[UUID | None, list[DriveItem]] = {}
            for it in all_items:
                by_parent.setdefault(it.parent_id, []).append(it)

            subtree: list[DriveItem] = []
            stack: list[DriveItem] = [root]
            while stack:
                current = stack.pop()
                subtree.append(current)
                stack.extend(by_parent.get(current.id, []))

            storage_keys_to_drop: list[str] = []
            for it in subtree:
                await trash_drive(uow, it.space_id, it)
                if it.storage_key:
                    storage_keys_to_drop.append(it.storage_key)

            await uow.drive.delete_tree(item_id)
            await uow.commit()

        # Best-effort cleanup after the DB commit. Failures here only
        # leak bytes — they never corrupt metadata.
        if self._store is not None:
            for key in storage_keys_to_drop:
                try:
                    await self._store.delete(key)
                except Exception:  # noqa: BLE001
                    pass


class ListDrive:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, *, space_id: UUID, parent_id: UUID | None) -> list[DriveItemDTO]:
        async with self._uow_factory() as uow:
            items = await uow.drive.list_children(space_id, parent_id)
            return [DriveItemDTO.from_entity(i) for i in items]


class GetDriveItem:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, item_id: UUID) -> DriveItemDTO:
        async with self._uow_factory() as uow:
            item = await uow.drive.get(item_id)
            if item is None:
                raise DriveItemNotFoundError("Drive item was not found.")
            return DriveItemDTO.from_entity(item, include_content=True)
