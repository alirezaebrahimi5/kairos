"""MCP tools for Kairos.

Each tool is a thin adapter that calls one application use case. The
tools never contain business logic; that lives in the domain and
application layers.

Note: we deliberately *do not* ``from __future__ import annotations``
here because FastMCP resolves tool parameter annotations with
``typing.get_type_hints`` at decoration time, which cannot see classes
defined inside a closure when they are stringified.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from fastmcp import FastMCP
from pydantic import BaseModel, Field

from app.application.calendar.use_cases import CreateEventCommand, UpdateEventCommand
from app.application.chat.use_cases import Chat  # noqa: F401  (re-exported for tests)
from app.application.docs.use_cases import CreateDocCommand, UpdateDocCommand
from app.application.drive.use_cases import (
    CreateFileCommand,
    CreateFolderCommand,
    UpdateDriveItemCommand,
)
from app.application.mail.use_cases import (
    DraftMailCommand,
    SendMailCommand,
    UpdateMailCommand,
)
from app.application.notes.use_cases import CreateNoteCommand, UpdateNoteCommand
from app.application.shared.pagination import Page
from app.application.sheets.use_cases import CreateSheetCommand, UpdateSheetCommand
from app.application.slides.use_cases import (
    AddSlideCommand,
    CreateDeckCommand,
    RemoveSlideCommand,
    UpdateDeckCommand,
    UpdateSlideCommand,
)
from app.application.spaces.use_cases import CreateSpaceCommand, UpdateSpaceCommand
from app.interfaces.mcp import dependencies as deps


def _dto(obj: object) -> dict[str, Any]:
    """Convert a frozen dataclass DTO into a JSON-safe dict."""
    from dataclasses import asdict, is_dataclass

    if is_dataclass(obj) and not isinstance(obj, type):
        data = asdict(obj)
    elif hasattr(obj, "__dict__"):
        data = dict(obj.__dict__)
    else:
        return {"value": obj}
    return _jsonify(data)


def _jsonify(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _jsonify(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonify(v) for v in value]
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


class _PageInput(BaseModel):
    limit: int = Field(default=50, ge=1, le=200)
    offset: int = Field(default=0, ge=0)


def register_tools(mcp: FastMCP) -> None:
    # ------------------------------------------------------------------
    # Spaces
    # ------------------------------------------------------------------
    class SpaceCreateInput(BaseModel):
        name: str = Field(min_length=1, max_length=60, description="Display name for the new space.")
        emoji: str = Field(default="🏡", max_length=8)
        color: str = Field(default="#1a73e8", max_length=16)

    @mcp.tool(name="space_create", description="Create a new Kairos space (workspace).")
    async def space_create(input: SpaceCreateInput) -> dict[str, Any]:
        dto = await deps.build_create_space().execute(CreateSpaceCommand(**input.model_dump()))
        return _dto(dto)

    @mcp.tool(name="space_list", description="List every space in this Kairos install.")
    async def space_list() -> dict[str, Any]:
        dtos = await deps.build_list_spaces().execute()
        return {"items": [_dto(d) for d in dtos], "total": len(dtos)}

    class SpaceIdInput(BaseModel):
        space_id: UUID

    @mcp.tool(name="space_get", description="Read a single space by id.")
    async def space_get(input: SpaceIdInput) -> dict[str, Any]:
        return _dto(await deps.build_get_space().execute(input.space_id))

    class SpaceUpdateInput(BaseModel):
        space_id: UUID
        name: str | None = None
        emoji: str | None = None
        color: str | None = None

    @mcp.tool(name="space_update", description="Rename or restyle a space.")
    async def space_update(input: SpaceUpdateInput) -> dict[str, Any]:
        return _dto(await deps.build_update_space().execute(UpdateSpaceCommand(**input.model_dump())))

    class SpaceDeleteInput(BaseModel):
        space_id: UUID
        confirm: bool = Field(description="Pass true to confirm irreversible deletion.")

    @mcp.tool(
        name="space_delete",
        description="Delete a space (destructive — requires confirm=true). At least one space must remain.",
    )
    async def space_delete(input: SpaceDeleteInput) -> dict[str, Any]:
        if not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_delete_space().execute(input.space_id)
        return {"ok": True}

    # ------------------------------------------------------------------
    # Docs
    # ------------------------------------------------------------------
    class DocCreateInput(BaseModel):
        space_id: UUID
        title: str = Field(min_length=1, max_length=160)
        content: str = ""

    @mcp.tool(name="doc_create", description="Create a new document inside a space.")
    async def doc_create(input: DocCreateInput) -> dict[str, Any]:
        return _dto(await deps.build_create_doc().execute(CreateDocCommand(**input.model_dump())))

    class DocListInput(_PageInput):
        space_id: UUID
        search: str | None = None

    @mcp.tool(name="doc_list", description="List documents in a space with optional search.")
    async def doc_list(input: DocListInput) -> dict[str, Any]:
        page = await deps.build_list_docs().execute(
            space_id=input.space_id,
            search=input.search,
            page=Page.of(input.limit, input.offset),
        )
        return {"items": [_dto(d) for d in page.items], "total": page.total}

    class DocIdInput(BaseModel):
        doc_id: UUID

    @mcp.tool(name="doc_get", description="Read a single document by id.")
    async def doc_get(input: DocIdInput) -> dict[str, Any]:
        return _dto(await deps.build_get_doc().execute(input.doc_id))

    class DocUpdateInput(BaseModel):
        doc_id: UUID
        title: str | None = None
        content: str | None = None

    @mcp.tool(name="doc_update", description="Rename or rewrite a document's content.")
    async def doc_update(input: DocUpdateInput) -> dict[str, Any]:
        return _dto(await deps.build_update_doc().execute(UpdateDocCommand(**input.model_dump())))

    class DocDeleteInput(BaseModel):
        doc_id: UUID
        confirm: bool

    @mcp.tool(name="doc_delete", description="Delete a document (destructive — requires confirm=true).")
    async def doc_delete(input: DocDeleteInput) -> dict[str, Any]:
        if not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_delete_doc().execute(input.doc_id)
        return {"ok": True}

    # ------------------------------------------------------------------
    # Notes
    # ------------------------------------------------------------------
    class NoteCreateInput(BaseModel):
        space_id: UUID
        title: str = Field(min_length=1, max_length=160)
        body: str = ""
        tags: list[str] = Field(default_factory=list)

    @mcp.tool(name="note_create", description="Create a new note with optional tags.")
    async def note_create(input: NoteCreateInput) -> dict[str, Any]:
        return _dto(await deps.build_create_note().execute(CreateNoteCommand(**input.model_dump())))

    class NoteListInput(_PageInput):
        space_id: UUID
        search: str | None = None
        tag: str | None = None

    @mcp.tool(name="note_list", description="List notes in a space with optional search/tag filter.")
    async def note_list(input: NoteListInput) -> dict[str, Any]:
        page = await deps.build_list_notes().execute(
            space_id=input.space_id,
            search=input.search,
            tag=input.tag,
            page=Page.of(input.limit, input.offset),
        )
        return {"items": [_dto(n) for n in page.items], "total": page.total}

    class NoteIdInput(BaseModel):
        note_id: UUID

    @mcp.tool(name="note_get", description="Read a single note by id.")
    async def note_get(input: NoteIdInput) -> dict[str, Any]:
        return _dto(await deps.build_get_note().execute(input.note_id))

    class NoteUpdateInput(BaseModel):
        note_id: UUID
        title: str | None = None
        body: str | None = None
        tags: list[str] | None = None
        pinned: bool | None = None

    @mcp.tool(name="note_update", description="Update a note's title, body, tags, or pinned state.")
    async def note_update(input: NoteUpdateInput) -> dict[str, Any]:
        return _dto(await deps.build_update_note().execute(UpdateNoteCommand(**input.model_dump())))

    class NoteDeleteInput(BaseModel):
        note_id: UUID
        confirm: bool

    @mcp.tool(name="note_delete", description="Delete a note (destructive — requires confirm=true).")
    async def note_delete(input: NoteDeleteInput) -> dict[str, Any]:
        if not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_delete_note().execute(input.note_id)
        return {"ok": True}

    # ------------------------------------------------------------------
    # Calendar
    # ------------------------------------------------------------------
    class EventCreateInput(BaseModel):
        space_id: UUID
        title: str = Field(min_length=1, max_length=160)
        starts_at: datetime
        ends_at: datetime
        description: str = ""
        location: str = ""
        color: str = "#1a73e8"
        all_day: bool = False

    @mcp.tool(name="event_create", description="Create a calendar event in the given space.")
    async def event_create(input: EventCreateInput) -> dict[str, Any]:
        return _dto(await deps.build_create_event().execute(CreateEventCommand(**input.model_dump())))

    class EventListInput(_PageInput):
        space_id: UUID
        since: datetime | None = None
        until: datetime | None = None
        search: str | None = None

    @mcp.tool(name="event_list", description="List events in a space within an optional time window.")
    async def event_list(input: EventListInput) -> dict[str, Any]:
        page = await deps.build_list_events().execute(
            space_id=input.space_id,
            since=input.since,
            until=input.until,
            search=input.search,
            page=Page.of(input.limit, input.offset),
        )
        return {"items": [_dto(e) for e in page.items], "total": page.total}

    class EventIdInput(BaseModel):
        event_id: UUID

    @mcp.tool(name="event_get", description="Read a single event by id.")
    async def event_get(input: EventIdInput) -> dict[str, Any]:
        return _dto(await deps.build_get_event().execute(input.event_id))

    class EventUpdateInput(BaseModel):
        event_id: UUID
        title: str | None = None
        description: str | None = None
        location: str | None = None
        color: str | None = None
        all_day: bool | None = None
        starts_at: datetime | None = None
        ends_at: datetime | None = None

    @mcp.tool(name="event_update", description="Reschedule or edit an event.")
    async def event_update(input: EventUpdateInput) -> dict[str, Any]:
        return _dto(await deps.build_update_event().execute(UpdateEventCommand(**input.model_dump())))

    class EventDeleteInput(BaseModel):
        event_id: UUID
        confirm: bool

    @mcp.tool(name="event_delete", description="Delete an event (destructive — requires confirm=true).")
    async def event_delete(input: EventDeleteInput) -> dict[str, Any]:
        if not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_delete_event().execute(input.event_id)
        return {"ok": True}

    # ------------------------------------------------------------------
    # Drive
    # ------------------------------------------------------------------
    class DriveFolderInput(BaseModel):
        space_id: UUID
        name: str
        parent_id: UUID | None = None

    @mcp.tool(name="drive_create_folder", description="Create a folder in the drive.")
    async def drive_create_folder(input: DriveFolderInput) -> dict[str, Any]:
        return _dto(await deps.build_create_folder().execute(CreateFolderCommand(**input.model_dump())))

    class DriveFileInput(BaseModel):
        space_id: UUID
        name: str
        parent_id: UUID | None = None
        content: str = ""
        mime_type: str = "text/plain"

    @mcp.tool(name="drive_create_file", description="Create a text file in the drive.")
    async def drive_create_file(input: DriveFileInput) -> dict[str, Any]:
        return _dto(await deps.build_create_file().execute(CreateFileCommand(**input.model_dump())))

    class DriveListInput(BaseModel):
        space_id: UUID
        parent_id: UUID | None = None

    @mcp.tool(name="drive_list", description="List direct children of a drive folder.")
    async def drive_list(input: DriveListInput) -> dict[str, Any]:
        items = await deps.build_list_drive().execute(space_id=input.space_id, parent_id=input.parent_id)
        return {"items": [_dto(i) for i in items]}

    class DriveIdInput(BaseModel):
        item_id: UUID

    @mcp.tool(name="drive_get", description="Read a drive item (file content included).")
    async def drive_get(input: DriveIdInput) -> dict[str, Any]:
        return _dto(await deps.build_get_drive().execute(input.item_id))

    class DriveUpdateInput(BaseModel):
        item_id: UUID
        name: str | None = None
        parent_id: UUID | None = None
        move: bool = False
        content: str | None = None
        mime_type: str | None = None

    @mcp.tool(name="drive_update", description="Rename, move, or rewrite a drive item.")
    async def drive_update(input: DriveUpdateInput) -> dict[str, Any]:
        return _dto(
            await deps.build_update_drive().execute(UpdateDriveItemCommand(**input.model_dump()))
        )

    class DriveDeleteInput(BaseModel):
        item_id: UUID
        confirm: bool

    @mcp.tool(
        name="drive_delete",
        description="Delete a drive item and its descendants (destructive — requires confirm=true).",
    )
    async def drive_delete(input: DriveDeleteInput) -> dict[str, Any]:
        if not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_delete_drive().execute(input.item_id)
        return {"ok": True}

    # ------------------------------------------------------------------
    # Mail
    # ------------------------------------------------------------------
    class MailSendInput(BaseModel):
        space_id: UUID
        sender: str
        recipient: str
        subject: str = ""
        body: str = ""

    @mcp.tool(name="mail_send", description="Send a mail message immediately.")
    async def mail_send(input: MailSendInput) -> dict[str, Any]:
        return _dto(await deps.build_send_mail().execute(SendMailCommand(**input.model_dump())))

    @mcp.tool(name="mail_draft", description="Save a draft message.")
    async def mail_draft(input: MailSendInput) -> dict[str, Any]:
        return _dto(await deps.build_draft_mail().execute(DraftMailCommand(**input.model_dump())))

    class MailListInput(_PageInput):
        space_id: UUID
        folder: str | None = None
        starred: bool | None = None
        search: str | None = None

    @mcp.tool(name="mail_list", description="List mails filtered by folder / starred / search.")
    async def mail_list(input: MailListInput) -> dict[str, Any]:
        page = await deps.build_list_mail().execute(
            space_id=input.space_id,
            folder=input.folder,
            starred=input.starred,
            search=input.search,
            page=Page.of(input.limit, input.offset),
        )
        return {"items": [_dto(m) for m in page.items], "total": page.total}

    class MailUpdateInput(BaseModel):
        mail_id: UUID
        subject: str | None = None
        body: str | None = None
        recipient: str | None = None
        read: bool | None = None
        starred: bool | None = None
        folder: str | None = None

    @mcp.tool(name="mail_update", description="Update a mail or move it between folders.")
    async def mail_update(input: MailUpdateInput) -> dict[str, Any]:
        return _dto(await deps.build_update_mail().execute(UpdateMailCommand(**input.model_dump())))

    class MailIdInput(BaseModel):
        mail_id: UUID
        confirm: bool = False

    @mcp.tool(
        name="mail_delete",
        description="Move a mail to trash; if already in trash and confirm=true it is permanently deleted.",
    )
    async def mail_delete(input: MailIdInput) -> dict[str, Any]:
        mail = await deps.build_get_mail().execute(input.mail_id)
        if mail.folder == "trash" and not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_delete_mail().execute(input.mail_id)
        return {"ok": True}

    # ------------------------------------------------------------------
    # Sheets
    # ------------------------------------------------------------------
    class SheetCreateInput(BaseModel):
        space_id: UUID
        title: str
        rows: int = 12
        cols: int = 6

    @mcp.tool(name="sheet_create", description="Create a new spreadsheet.")
    async def sheet_create(input: SheetCreateInput) -> dict[str, Any]:
        return _dto(await deps.build_create_sheet().execute(CreateSheetCommand(**input.model_dump())))

    class SheetListInput(BaseModel):
        space_id: UUID

    @mcp.tool(name="sheet_list", description="List spreadsheets in a space.")
    async def sheet_list(input: SheetListInput) -> dict[str, Any]:
        dtos = await deps.build_list_sheets().execute(input.space_id)
        return {"items": [_dto(d) for d in dtos]}

    class SheetIdInput(BaseModel):
        sheet_id: UUID

    @mcp.tool(name="sheet_get", description="Read a spreadsheet by id.")
    async def sheet_get(input: SheetIdInput) -> dict[str, Any]:
        return _dto(await deps.build_get_sheet().execute(input.sheet_id))

    class SheetUpdateInput(BaseModel):
        sheet_id: UUID
        title: str | None = None
        rows: int | None = None
        cols: int | None = None
        cells: dict[str, str] | None = None

    @mcp.tool(name="sheet_update", description="Rename, resize, or edit cells (keys are 'row:col').")
    async def sheet_update(input: SheetUpdateInput) -> dict[str, Any]:
        payload = input.model_dump(exclude_none=True)
        return _dto(await deps.build_update_sheet().execute(UpdateSheetCommand(**payload)))

    class SheetDeleteInput(BaseModel):
        sheet_id: UUID
        confirm: bool

    @mcp.tool(name="sheet_delete", description="Delete a spreadsheet (destructive — requires confirm=true).")
    async def sheet_delete(input: SheetDeleteInput) -> dict[str, Any]:
        if not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_delete_sheet().execute(input.sheet_id)
        return {"ok": True}

    # ------------------------------------------------------------------
    # Slides / Decks
    # ------------------------------------------------------------------
    class DeckCreateInput(BaseModel):
        space_id: UUID
        title: str

    @mcp.tool(name="deck_create", description="Create a new slide deck with a starter title slide.")
    async def deck_create(input: DeckCreateInput) -> dict[str, Any]:
        return _dto(await deps.build_create_deck().execute(CreateDeckCommand(**input.model_dump())))

    class DeckListInput(BaseModel):
        space_id: UUID

    @mcp.tool(name="deck_list", description="List slide decks in a space.")
    async def deck_list(input: DeckListInput) -> dict[str, Any]:
        dtos = await deps.build_list_decks().execute(input.space_id)
        return {"items": [_dto(d) for d in dtos]}

    class DeckIdInput(BaseModel):
        deck_id: UUID

    @mcp.tool(name="deck_get", description="Read a slide deck and its slides.")
    async def deck_get(input: DeckIdInput) -> dict[str, Any]:
        return _dto(await deps.build_get_deck().execute(input.deck_id))

    class DeckUpdateInput(BaseModel):
        deck_id: UUID
        title: str | None = None

    @mcp.tool(name="deck_update", description="Rename a slide deck.")
    async def deck_update(input: DeckUpdateInput) -> dict[str, Any]:
        return _dto(await deps.build_update_deck().execute(UpdateDeckCommand(**input.model_dump())))

    class DeckDeleteInput(BaseModel):
        deck_id: UUID
        confirm: bool

    @mcp.tool(name="deck_delete", description="Delete a deck (destructive — requires confirm=true).")
    async def deck_delete(input: DeckDeleteInput) -> dict[str, Any]:
        if not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_delete_deck().execute(input.deck_id)
        return {"ok": True}

    class SlideAddInput(BaseModel):
        deck_id: UUID
        title: str = "New slide"
        body: str = ""
        background: str = "#ffffff"

    @mcp.tool(name="slide_add", description="Append a slide to a deck.")
    async def slide_add(input: SlideAddInput) -> dict[str, Any]:
        return _dto(await deps.build_add_slide().execute(AddSlideCommand(**input.model_dump())))

    class SlideUpdateInput(BaseModel):
        deck_id: UUID
        slide_id: UUID
        title: str | None = None
        body: str | None = None
        background: str | None = None

    @mcp.tool(name="slide_update", description="Edit a slide inside a deck.")
    async def slide_update(input: SlideUpdateInput) -> dict[str, Any]:
        return _dto(
            await deps.build_update_slide().execute(UpdateSlideCommand(**input.model_dump(exclude_none=True)))
        )

    class SlideRemoveInput(BaseModel):
        deck_id: UUID
        slide_id: UUID
        confirm: bool

    @mcp.tool(name="slide_remove", description="Remove a slide from a deck (destructive — requires confirm=true).")
    async def slide_remove(input: SlideRemoveInput) -> dict[str, Any]:
        if not input.confirm:
            return {"ok": False, "reason": "confirmation_required"}
        await deps.build_remove_slide().execute(
            RemoveSlideCommand(deck_id=input.deck_id, slide_id=input.slide_id)
        )
        return {"ok": True}

    # ------------------------------------------------------------------
    # Chat / workflow
    # ------------------------------------------------------------------
    class ChatInput(BaseModel):
        space_id: UUID
        message: str = Field(min_length=1, max_length=2000)

    @mcp.tool(
        name="chat",
        description=(
            "Natural-language orchestration. Give a single user instruction "
            "referencing a space_id and receive a structured reply with the "
            "actions Kairos performed."
        ),
    )
    async def chat(input: ChatInput) -> dict[str, Any]:
        turn = await deps.build_chat().execute(space_id=input.space_id, message=input.message)
        return {
            "reply": turn.reply,
            "intent": turn.intent,
            "actions": [_dto(a) for a in turn.actions],
        }
