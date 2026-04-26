from __future__ import annotations

from dataclasses import dataclass, field
from uuid import UUID

from app.application.sheets.dto import SheetDTO
from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.trash.use_cases import trash_sheet
from app.domain.sheets.entities import Sheet
from app.domain.sheets.errors import SheetNotFoundError
from app.domain.shared.ids import resolve_id
from app.domain.spaces.errors import SpaceNotFoundError


@dataclass(frozen=True)
class CreateSheetCommand:
    space_id: UUID
    title: str
    rows: int = 12
    cols: int = 6
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateSheetCommand:
    sheet_id: UUID
    title: str | None = None
    rows: int | None = None
    cols: int | None = None
    cells: dict[str, str] = field(default_factory=dict)
    if_match: str | None = None


class CreateSheet:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: CreateSheetCommand) -> SheetDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            sheet_id = resolve_id(command.id)
            existing = await uow.sheets.get(sheet_id)
            if existing is not None:
                return SheetDTO.from_entity(existing)
            sheet = Sheet.create(
                id=sheet_id,
                space_id=command.space_id,
                title=command.title,
                rows=command.rows,
                cols=command.cols,
            )
            await uow.sheets.add(sheet)
            await uow.commit()
            return SheetDTO.from_entity(sheet)


class UpdateSheet:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: UpdateSheetCommand) -> SheetDTO:
        async with self._uow_factory() as uow:
            sheet = await uow.sheets.get(command.sheet_id)
            if sheet is None:
                raise SheetNotFoundError("Sheet was not found.")
            ensure_unmodified(command.if_match, sheet.updated_at)
            if command.title is not None:
                sheet.rename(command.title)
            if command.rows is not None or command.cols is not None:
                sheet.resize(
                    rows=command.rows or sheet.rows,
                    cols=command.cols or sheet.cols,
                )
            if command.cells:
                sheet.bulk_set(command.cells)
            await uow.sheets.update(sheet)
            await uow.commit()
            return SheetDTO.from_entity(sheet)


class DeleteSheet:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, sheet_id: UUID) -> None:
        async with self._uow_factory() as uow:
            sheet = await uow.sheets.get(sheet_id)
            if sheet is None:
                raise SheetNotFoundError("Sheet was not found.")
            await trash_sheet(uow, sheet.space_id, sheet)
            await uow.sheets.delete(sheet_id)
            await uow.commit()


class ListSheets:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, space_id: UUID) -> list[SheetDTO]:
        async with self._uow_factory() as uow:
            sheets = await uow.sheets.list_for_space(space_id)
            return [SheetDTO.from_entity(s) for s in sheets]


class GetSheet:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, sheet_id: UUID) -> SheetDTO:
        async with self._uow_factory() as uow:
            sheet = await uow.sheets.get(sheet_id)
            if sheet is None:
                raise SheetNotFoundError("Sheet was not found.")
            return SheetDTO.from_entity(sheet)
