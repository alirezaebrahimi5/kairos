from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status
from pydantic import BaseModel, Field

from app.application.spaces.dto import SpaceDTO
from app.application.spaces.use_cases import (
    CreateSpace,
    CreateSpaceCommand,
    DeleteSpace,
    GetSpace,
    ListSpaces,
    UpdateSpace,
    UpdateSpaceCommand,
)
from app.application.trash.serialize import (
    load_deck,
    load_doc,
    load_drive,
    load_event,
    load_note,
    load_sheet,
)
from app.domain.mail.entities import Mail, MailFolder
from app.domain.spaces.errors import SpaceNotFoundError
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory
from app.interfaces.api.dependencies import (
    get_create_space,
    get_delete_space,
    get_list_spaces,
    get_space,
    get_update_space,
)
from app.interfaces.api.etag import attach_etag
from app.interfaces.api.security import AuthContext, require_user

router = APIRouter(prefix="/spaces", tags=["spaces"])


class SpaceResponse(BaseModel):
    id: UUID
    name: str
    emoji: str
    color: str
    owner_id: UUID | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dto(cls, dto: SpaceDTO) -> SpaceResponse:
        return cls(
            id=dto.id,
            name=dto.name,
            emoji=dto.emoji,
            color=dto.color,
            owner_id=dto.owner_id,
            created_at=dto.created_at,
            updated_at=dto.updated_at,
        )


class CreateSpaceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    emoji: str = Field(default="🏡", max_length=8)
    color: str = Field(default="#1a73e8", max_length=16)
    id: UUID | None = None


class UpdateSpaceRequest(BaseModel):
    name: str | None = Field(default=None, max_length=60)
    emoji: str | None = Field(default=None, max_length=8)
    color: str | None = Field(default=None, max_length=16)


@router.get("", response_model=list[SpaceResponse])
async def list_spaces(
    ctx: AuthContext = Depends(require_user),
    uc: ListSpaces = Depends(get_list_spaces),
) -> list[SpaceResponse]:
    spaces = await uc.execute(owner_id=ctx.user_id)
    return [SpaceResponse.from_dto(s) for s in spaces]


@router.post("", response_model=SpaceResponse, status_code=status.HTTP_201_CREATED)
async def create_space(
    request: CreateSpaceRequest,
    response: Response,
    ctx: AuthContext = Depends(require_user),
    uc: CreateSpace = Depends(get_create_space),
) -> SpaceResponse:
    dto = await uc.execute(
        CreateSpaceCommand(**request.model_dump(), owner_id=ctx.user_id)
    )
    attach_etag(response, dto.updated_at)
    return SpaceResponse.from_dto(dto)


@router.get("/{space_id}", response_model=SpaceResponse)
async def get_space_by_id(
    space_id: UUID,
    response: Response,
    ctx: AuthContext = Depends(require_user),
    uc: GetSpace = Depends(get_space),
) -> SpaceResponse:
    dto = await uc.execute(space_id, owner_id=ctx.user_id)
    attach_etag(response, dto.updated_at)
    return SpaceResponse.from_dto(dto)


@router.patch("/{space_id}", response_model=SpaceResponse)
async def update_space(
    space_id: UUID,
    request: UpdateSpaceRequest,
    response: Response,
    ctx: AuthContext = Depends(require_user),
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateSpace = Depends(get_update_space),
) -> SpaceResponse:
    dto = await uc.execute(
        UpdateSpaceCommand(
            space_id=space_id,
            if_match=if_match,
            **request.model_dump(),
        ),
        owner_id=ctx.user_id,
    )
    attach_etag(response, dto.updated_at)
    return SpaceResponse.from_dto(dto)


@router.delete("/{space_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_space(
    space_id: UUID,
    ctx: AuthContext = Depends(require_user),
    uc: DeleteSpace = Depends(get_delete_space),
) -> None:
    await uc.execute(space_id, owner_id=ctx.user_id)


class SpaceExportResponse(BaseModel):
    """Self-contained JSON snapshot of everything inside a single space.

    Useful for backups, migrations between installs, and for giving users
    a clean exit path. The shape mirrors the individual list endpoints so
    the frontend can re-hydrate without any extra translation.
    """

    version: int = 1
    exported_at: datetime
    space: SpaceResponse
    docs: list[dict[str, Any]]
    notes: list[dict[str, Any]]
    events: list[dict[str, Any]]
    drive: list[dict[str, Any]]
    mail: list[dict[str, Any]]
    sheets: list[dict[str, Any]]
    decks: list[dict[str, Any]]


def _dto_dict(dto: object) -> dict[str, Any]:
    """Turn a dataclass-like DTO into a plain JSON-safe dict."""
    data = dict(dto.__dict__)
    for k, v in list(data.items()):
        if isinstance(v, UUID):
            data[k] = str(v)
        elif isinstance(v, datetime):
            data[k] = v.isoformat()
    return data


async def _assert_owned_space(space_id: UUID, ctx: AuthContext) -> None:
    async with sqlalchemy_uow_factory() as uow:
        space = await uow.spaces.get(space_id)
        if space is None or space.owner_id not in (None, ctx.user_id):
            raise SpaceNotFoundError("Space was not found.")


@router.get("/{space_id}/export", response_model=SpaceExportResponse, tags=["spaces", "export"])
async def export_space(
    space_id: UUID,
    ctx: AuthContext = Depends(require_user),
) -> SpaceExportResponse:
    """Dump the full contents of a space as JSON — every entity, every field."""

    from app.application.calendar.dto import EventDTO
    from app.application.docs.dto import DocDTO
    from app.application.drive.dto import DriveItemDTO
    from app.application.mail.dto import MailDTO
    from app.application.notes.dto import NoteDTO
    from app.application.sheets.dto import SheetDTO
    from app.application.slides.dto import SlideDeckDTO

    await _assert_owned_space(space_id, ctx)

    async with sqlalchemy_uow_factory() as uow:
        space = await uow.spaces.get(space_id)
        if space is None:
            raise SpaceNotFoundError("Space was not found.")

        docs, _ = await uow.docs.list_for_space(space_id, search=None, limit=10_000, offset=0)
        notes, _ = await uow.notes.list_for_space(
            space_id, search=None, tag=None, limit=10_000, offset=0
        )
        events, _ = await uow.events.list_for_space(
            space_id, since=None, until=None, search=None, limit=10_000, offset=0
        )
        mails, _ = await uow.mail.list_for_space(
            space_id, folder=None, starred=None, search=None, limit=10_000, offset=0
        )
        drive_items = await uow.drive.list_for_space(space_id)
        sheets = await uow.sheets.list_for_space(space_id)
        decks = await uow.decks.list_for_space(space_id)

    return SpaceExportResponse(
        exported_at=datetime.now(UTC),
        space=SpaceResponse.from_dto(SpaceDTO.from_entity(space)),
        docs=[_dto_dict(DocDTO.from_entity(d)) for d in docs],
        notes=[_dto_dict(NoteDTO.from_entity(n)) for n in notes],
        events=[_dto_dict(EventDTO.from_entity(e)) for e in events],
        drive=[_dto_dict(DriveItemDTO.from_entity(i, include_content=True)) for i in drive_items],
        mail=[_dto_dict(MailDTO.from_entity(m)) for m in mails],
        sheets=[_dto_dict(SheetDTO.from_entity(s)) for s in sheets],
        decks=[
            {
                **_dto_dict(SlideDeckDTO.from_entity(d)),
                "slides": [s.__dict__ | {"id": str(s.id)} for s in SlideDeckDTO.from_entity(d).slides],
            }
            for d in decks
        ],
    )


class ImportSpaceRequest(BaseModel):
    """Accepts the same shape produced by the ``/export`` endpoint.

    Items with ids that already exist in the space are skipped, so the
    operation is idempotent: re-running the same import is a no-op.
    Missing items are created with their original ids, timestamps, and
    content. This pairs with Export to give users a real backup/restore
    round-trip.
    """

    version: int = 1
    docs: list[dict[str, Any]] = Field(default_factory=list)
    notes: list[dict[str, Any]] = Field(default_factory=list)
    events: list[dict[str, Any]] = Field(default_factory=list)
    drive: list[dict[str, Any]] = Field(default_factory=list)
    mail: list[dict[str, Any]] = Field(default_factory=list)
    sheets: list[dict[str, Any]] = Field(default_factory=list)
    decks: list[dict[str, Any]] = Field(default_factory=list)


class ImportSpaceResponse(BaseModel):
    imported: dict[str, int]
    skipped: dict[str, int]


def _parse_mail(payload: dict[str, Any]) -> Mail:
    return Mail(
        id=UUID(str(payload["id"])),
        space_id=UUID(str(payload["space_id"])),
        folder=MailFolder(str(payload.get("folder") or "inbox")),
        sender=str(payload.get("sender") or ""),
        recipient=str(payload.get("recipient") or ""),
        subject=str(payload.get("subject") or "(no subject)"),
        body=str(payload.get("body") or ""),
        read=bool(payload.get("read") or False),
        starred=bool(payload.get("starred") or False),
        sent_at=datetime.fromisoformat(str(payload["sent_at"])),
        updated_at=datetime.fromisoformat(str(payload["updated_at"])),
    )


@router.post(
    "/{space_id}/import",
    response_model=ImportSpaceResponse,
    tags=["spaces", "export"],
)
async def import_space(
    space_id: UUID,
    request: ImportSpaceRequest,
    ctx: AuthContext = Depends(require_user),
) -> ImportSpaceResponse:
    """Restore entities from a previously-exported space snapshot."""

    await _assert_owned_space(space_id, ctx)

    imported: dict[str, int] = {k: 0 for k in ("docs", "notes", "events", "drive", "mail", "sheets", "decks")}
    skipped: dict[str, int] = {k: 0 for k in imported}

    async with sqlalchemy_uow_factory() as uow:
        if await uow.spaces.get(space_id) is None:
            raise SpaceNotFoundError("Space was not found.")

        for raw in request.docs:
            raw = {**raw, "space_id": str(space_id)}
            doc = load_doc(raw)
            if await uow.docs.get(doc.id) is not None:
                skipped["docs"] += 1
                continue
            await uow.docs.add(doc)
            imported["docs"] += 1

        for raw in request.notes:
            raw = {**raw, "space_id": str(space_id)}
            note = load_note(raw)
            if await uow.notes.get(note.id) is not None:
                skipped["notes"] += 1
                continue
            await uow.notes.add(note)
            imported["notes"] += 1

        for raw in request.events:
            raw = {**raw, "space_id": str(space_id)}
            event = load_event(raw)
            if await uow.events.get(event.id) is not None:
                skipped["events"] += 1
                continue
            await uow.events.add(event)
            imported["events"] += 1

        # Drive: import folders first (parent_id resolution), then files.
        # Orphaned items fall back to root so the FK always holds.
        drive_payloads = [{**r, "space_id": str(space_id)} for r in request.drive]
        drive_payloads.sort(key=lambda r: 0 if r.get("kind") == "folder" else 1)
        for raw in drive_payloads:
            item = load_drive(raw)
            if await uow.drive.get(item.id) is not None:
                skipped["drive"] += 1
                continue
            if item.parent_id is not None and await uow.drive.get(item.parent_id) is None:
                item.parent_id = None
            await uow.drive.add(item)
            imported["drive"] += 1

        for raw in request.mail:
            raw = {**raw, "space_id": str(space_id)}
            mail = _parse_mail(raw)
            if await uow.mail.get(mail.id) is not None:
                skipped["mail"] += 1
                continue
            await uow.mail.add(mail)
            imported["mail"] += 1

        for raw in request.sheets:
            raw = {**raw, "space_id": str(space_id)}
            sheet = load_sheet(raw)
            if await uow.sheets.get(sheet.id) is not None:
                skipped["sheets"] += 1
                continue
            await uow.sheets.add(sheet)
            imported["sheets"] += 1

        for raw in request.decks:
            raw = {**raw, "space_id": str(space_id)}
            deck = load_deck(raw)
            if await uow.decks.get(deck.id) is not None:
                skipped["decks"] += 1
                continue
            await uow.decks.add(deck)
            imported["decks"] += 1

        await uow.commit()

    return ImportSpaceResponse(imported=imported, skipped=skipped)
