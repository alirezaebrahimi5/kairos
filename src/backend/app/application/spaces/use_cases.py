"""Use cases for the Spaces bounded context."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.spaces.dto import SpaceDTO
from app.domain.shared.ids import resolve_id
from app.domain.spaces.entities import Space
from app.domain.spaces.errors import LastSpaceDeletionForbiddenError, SpaceNotFoundError


@dataclass(frozen=True)
class CreateSpaceCommand:
    name: str
    emoji: str = "🏡"
    color: str = "#1a73e8"
    id: UUID | None = None
    owner_id: UUID | None = None


@dataclass(frozen=True)
class UpdateSpaceCommand:
    space_id: UUID
    name: str | None = None
    emoji: str | None = None
    color: str | None = None
    if_match: str | None = None


class CreateSpace:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: CreateSpaceCommand) -> SpaceDTO:
        async with self._uow_factory() as uow:
            space_id = resolve_id(command.id)
            existing = await uow.spaces.get(space_id)
            if existing is not None:
                return SpaceDTO.from_entity(existing)
            space = Space.create(
                id=space_id,
                name=command.name,
                emoji=command.emoji,
                color=command.color,
                owner_id=command.owner_id,
            )
            await uow.spaces.add(space)
            await uow.commit()
            return SpaceDTO.from_entity(space)


class UpdateSpace:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(
        self,
        command: UpdateSpaceCommand,
        *,
        owner_id: UUID | None = None,
    ) -> SpaceDTO:
        async with self._uow_factory() as uow:
            space = await uow.spaces.get(command.space_id)
            if space is None:
                raise SpaceNotFoundError("Space was not found.")
            if owner_id is not None and space.owner_id not in (None, owner_id):
                raise SpaceNotFoundError("Space was not found.")
            ensure_unmodified(command.if_match, space.updated_at)
            if command.name is not None:
                space.rename(command.name)
            space.restyle(emoji=command.emoji, color=command.color)
            await uow.spaces.update(space)
            await uow.commit()
            return SpaceDTO.from_entity(space)


class DeleteSpace:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, space_id: UUID, *, owner_id: UUID | None = None) -> None:
        async with self._uow_factory() as uow:
            space = await uow.spaces.get(space_id)
            if space is None:
                raise SpaceNotFoundError("Space was not found.")
            if owner_id is not None and space.owner_id not in (None, owner_id):
                raise SpaceNotFoundError("Space was not found.")
            total = (
                await uow.spaces.count_for_owner(owner_id)
                if owner_id is not None
                else await uow.spaces.count()
            )
            if total <= 1:
                raise LastSpaceDeletionForbiddenError("You must keep at least one space.")
            await uow.spaces.delete(space_id)
            await uow.commit()


class ListSpaces:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, *, owner_id: UUID | None = None) -> list[SpaceDTO]:
        async with self._uow_factory() as uow:
            if owner_id is None:
                spaces = await uow.spaces.list_all()
            else:
                spaces = await uow.spaces.list_for_owner(owner_id)
            return [SpaceDTO.from_entity(s) for s in spaces]


class GetSpace:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, space_id: UUID, *, owner_id: UUID | None = None) -> SpaceDTO:
        async with self._uow_factory() as uow:
            space = await uow.spaces.get(space_id)
            if space is None:
                raise SpaceNotFoundError("Space was not found.")
            if owner_id is not None and space.owner_id not in (None, owner_id):
                raise SpaceNotFoundError("Space was not found.")
            return SpaceDTO.from_entity(space)
