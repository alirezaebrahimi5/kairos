"""Chat use case: turn a user's natural-language message into one or
more application actions and a human-readable reply.

Every action the chatbot performs goes through the regular application
use cases, which means the chatbot obeys the same domain rules as the
REST/MCP surfaces.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.application.calendar.use_cases import (
    CreateEvent,
    CreateEventCommand,
    ListEvents,
)
from app.application.chat.intents import Intent, IntentKind, route
from app.application.docs.use_cases import CreateDoc, CreateDocCommand, ListDocs
from app.application.mail.use_cases import ListMail, SendMail, SendMailCommand
from app.application.notes.use_cases import CreateNote, CreateNoteCommand, ListNotes
from app.application.sheets.use_cases import CreateSheet, CreateSheetCommand
from app.application.shared.pagination import Page
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.slides.use_cases import CreateDeck, CreateDeckCommand


@dataclass(frozen=True)
class ChatAction:
    """A structured description of something the bot did.

    The frontend uses this to refresh its local caches / navigate."""

    tool: str
    args: dict[str, Any]
    result: dict[str, Any] | None = None


@dataclass(frozen=True)
class ChatTurn:
    reply: str
    intent: str
    actions: list[ChatAction] = field(default_factory=list)


def _fmt_dt(value: datetime) -> str:
    return value.astimezone().strftime("%a %b %d · %H:%M")


class Chat:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    async def execute(self, *, space_id: UUID, message: str) -> ChatTurn:
        intent = route(message)
        handler = getattr(self, f"_handle_{intent.kind.value}", None)
        if handler is None:
            return ChatTurn(
                reply=self._help_text(),
                intent=intent.kind.value,
                actions=[],
            )
        return await handler(space_id, intent)

    def _help_text(self) -> str:
        return (
            "I can drive your Kairos workspace for you. Try things like:\n"
            "• *create a doc called Project Plan*\n"
            "• *new note called ideas #brainstorm*\n"
            "• *add event tomorrow 15:00 design review*\n"
            "• *what's on my calendar this week?*\n"
            "• *email me@example.com subject Hello saying Just checking in*\n"
            "• *give me an overview of this space*"
        )

    async def _handle_help(self, space_id: UUID, intent: Intent) -> ChatTurn:
        return ChatTurn(reply=self._help_text(), intent=intent.kind.value)

    async def _handle_unknown(self, space_id: UUID, intent: Intent) -> ChatTurn:
        return ChatTurn(
            reply=(
                "I didn't catch that. Ask me to create a doc/note/event/sheet/deck, "
                "list your docs/notes/events, send mail, or give a summary."
            ),
            intent=intent.kind.value,
        )

    async def _handle_create_doc(self, space_id: UUID, intent: Intent) -> ChatTurn:
        title = str(intent.args.get("title") or "Untitled doc")
        dto = await CreateDoc(self._uow).execute(CreateDocCommand(space_id=space_id, title=title))
        return ChatTurn(
            reply=f"Created a doc titled “{dto.title}”.",
            intent=intent.kind.value,
            actions=[
                ChatAction(
                    tool="doc_create",
                    args={"title": title},
                    result={"id": str(dto.id), "title": dto.title},
                )
            ],
        )

    async def _handle_list_docs(self, space_id: UUID, intent: Intent) -> ChatTurn:
        page = await ListDocs(self._uow).execute(space_id=space_id, page=Page.of(10, 0))
        if not page.items:
            return ChatTurn(reply="You don't have any documents in this space yet.", intent=intent.kind.value)
        lines = "\n".join(f"• {d.title}" for d in page.items[:10])
        return ChatTurn(
            reply=f"You have {page.total} document(s). Most recent:\n{lines}",
            intent=intent.kind.value,
            actions=[
                ChatAction(
                    tool="doc_list",
                    args={"space_id": str(space_id)},
                    result={"count": page.total},
                )
            ],
        )

    async def _handle_create_note(self, space_id: UUID, intent: Intent) -> ChatTurn:
        title = str(intent.args.get("title") or "Untitled note")
        tags = list(intent.args.get("tags") or [])
        dto = await CreateNote(self._uow).execute(
            CreateNoteCommand(space_id=space_id, title=title, tags=tags)
        )
        tag_suffix = f" (tags: {', '.join(dto.tags)})" if dto.tags else ""
        return ChatTurn(
            reply=f"Created note “{dto.title}”{tag_suffix}.",
            intent=intent.kind.value,
            actions=[
                ChatAction(
                    tool="note_create",
                    args={"title": title, "tags": tags},
                    result={"id": str(dto.id), "title": dto.title},
                )
            ],
        )

    async def _handle_list_notes(self, space_id: UUID, intent: Intent) -> ChatTurn:
        page = await ListNotes(self._uow).execute(space_id=space_id, page=Page.of(10, 0))
        if not page.items:
            return ChatTurn(reply="No notes in this space yet.", intent=intent.kind.value)
        lines = "\n".join(f"• {n.title}" for n in page.items[:10])
        return ChatTurn(
            reply=f"You have {page.total} note(s). Most recent:\n{lines}",
            intent=intent.kind.value,
            actions=[ChatAction(tool="note_list", args={}, result={"count": page.total})],
        )

    async def _handle_create_event(self, space_id: UUID, intent: Intent) -> ChatTurn:
        title = str(intent.args.get("title") or "New event")
        starts = datetime.fromisoformat(intent.args["starts_at"])
        ends = datetime.fromisoformat(intent.args["ends_at"])
        dto = await CreateEvent(self._uow).execute(
            CreateEventCommand(space_id=space_id, title=title, starts_at=starts, ends_at=ends)
        )
        return ChatTurn(
            reply=f"Scheduled “{dto.title}” for {_fmt_dt(dto.starts_at)}.",
            intent=intent.kind.value,
            actions=[
                ChatAction(
                    tool="event_create",
                    args={"title": title, "starts_at": starts.isoformat()},
                    result={"id": str(dto.id), "title": dto.title},
                )
            ],
        )

    async def _handle_list_events(self, space_id: UUID, intent: Intent) -> ChatTurn:
        days = int(intent.args.get("days") or 7)
        now = datetime.now(timezone.utc)
        until = now + timedelta(days=days)
        page = await ListEvents(self._uow).execute(
            space_id=space_id, since=now, until=until, page=Page.of(25, 0)
        )
        if not page.items:
            return ChatTurn(
                reply=f"Nothing on your calendar in the next {days} day(s).",
                intent=intent.kind.value,
            )
        lines = "\n".join(f"• {_fmt_dt(e.starts_at)} — {e.title}" for e in page.items[:10])
        return ChatTurn(
            reply=f"Next {min(len(page.items), 10)} event(s):\n{lines}",
            intent=intent.kind.value,
            actions=[ChatAction(tool="event_list", args={"days": days}, result={"count": len(page.items)})],
        )

    async def _handle_create_sheet(self, space_id: UUID, intent: Intent) -> ChatTurn:
        title = str(intent.args.get("title") or "New sheet")
        dto = await CreateSheet(self._uow).execute(CreateSheetCommand(space_id=space_id, title=title))
        return ChatTurn(
            reply=f"Created sheet “{dto.title}”.",
            intent=intent.kind.value,
            actions=[
                ChatAction(tool="sheet_create", args={"title": title}, result={"id": str(dto.id)})
            ],
        )

    async def _handle_create_deck(self, space_id: UUID, intent: Intent) -> ChatTurn:
        title = str(intent.args.get("title") or "New deck")
        dto = await CreateDeck(self._uow).execute(CreateDeckCommand(space_id=space_id, title=title))
        return ChatTurn(
            reply=f"Created presentation “{dto.title}” with a title slide.",
            intent=intent.kind.value,
            actions=[
                ChatAction(tool="deck_create", args={"title": title}, result={"id": str(dto.id)})
            ],
        )

    async def _handle_send_mail(self, space_id: UUID, intent: Intent) -> ChatTurn:
        recipient = str(intent.args["recipient"])
        subject = str(intent.args.get("subject") or "Quick note")
        body = str(intent.args.get("body") or "")
        dto = await SendMail(self._uow).execute(
            SendMailCommand(
                space_id=space_id,
                sender="me@kairos.local",
                recipient=recipient,
                subject=subject,
                body=body,
            )
        )
        return ChatTurn(
            reply=f"Sent “{dto.subject}” to {dto.recipient}.",
            intent=intent.kind.value,
            actions=[
                ChatAction(
                    tool="mail_send",
                    args={"recipient": recipient, "subject": subject},
                    result={"id": str(dto.id)},
                )
            ],
        )

    async def _handle_list_mail(self, space_id: UUID, intent: Intent) -> ChatTurn:
        folder = str(intent.args.get("folder") or "inbox")
        page = await ListMail(self._uow).execute(
            space_id=space_id, folder=folder, page=Page.of(10, 0)
        )
        if not page.items:
            return ChatTurn(reply=f"Your {folder} is empty.", intent=intent.kind.value)
        lines = "\n".join(f"• {m.subject} — {m.sender}" for m in page.items[:10])
        return ChatTurn(
            reply=f"{folder.title()} ({page.total} item(s)):\n{lines}",
            intent=intent.kind.value,
            actions=[ChatAction(tool="mail_list", args={"folder": folder}, result={"count": page.total})],
        )

    async def _handle_summarize(self, space_id: UUID, intent: Intent) -> ChatTurn:
        now = datetime.now(timezone.utc)
        docs = await ListDocs(self._uow).execute(space_id=space_id, page=Page.of(5, 0))
        notes = await ListNotes(self._uow).execute(space_id=space_id, page=Page.of(5, 0))
        events = await ListEvents(self._uow).execute(
            space_id=space_id,
            since=now,
            until=now + timedelta(days=7),
            page=Page.of(5, 0),
        )
        lines = [
            f"📄 Docs: {docs.total}",
            f"🗒️ Notes: {notes.total}",
            f"📅 Upcoming events (7d): {events.total}",
        ]
        if events.items:
            lines.append("Next: " + ", ".join(e.title for e in events.items[:3]))
        return ChatTurn(
            reply="Overview of this space:\n" + "\n".join(lines),
            intent=intent.kind.value,
            actions=[
                ChatAction(
                    tool="space_summary",
                    args={},
                    result={"docs": docs.total, "notes": notes.total, "events": events.total},
                )
            ],
        )
