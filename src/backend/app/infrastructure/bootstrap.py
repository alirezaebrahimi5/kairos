"""Idempotent seed: make sure every fresh DB has at least one space
with a gentle welcome document/note/event so the UI is usable out of
the box."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.application.calendar.use_cases import CreateEvent, CreateEventCommand
from app.application.docs.use_cases import CreateDoc, CreateDocCommand
from app.application.notes.use_cases import CreateNote, CreateNoteCommand
from app.application.spaces.use_cases import CreateSpace, CreateSpaceCommand, ListSpaces
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory


async def seed_initial_data() -> None:
    uow_factory = sqlalchemy_uow_factory
    spaces = await ListSpaces(uow_factory).execute()
    if spaces:
        return

    # Seeded spaces are unowned (owner_id=None) so they light up for
    # both ``AUTH_ENABLED=false`` (local fallback user) and the first
    # user in ``AUTH_ENABLED=true`` mode.
    personal = await CreateSpace(uow_factory).execute(
        CreateSpaceCommand(name="Personal", emoji="🏡", color="#1a73e8")
    )
    await CreateSpace(uow_factory).execute(
        CreateSpaceCommand(name="Work", emoji="💼", color="#ea4335")
    )

    await CreateDoc(uow_factory).execute(
        CreateDocCommand(
            space_id=personal.id,
            title="Welcome to Kairos",
            content=(
                "Kairos brings your docs, sheets, slides, mail, drive, calendar and notes\n"
                "into one place — powered by a clean DDD backend and an MCP-enabled\n"
                "chatbot. Try asking the chat: 'create a note called ideas'."
            ),
        )
    )
    await CreateNote(uow_factory).execute(
        CreateNoteCommand(
            space_id=personal.id,
            title="Quick capture",
            body="Jot anything here. The chatbot can read/write notes for you.",
            tags=["welcome"],
        )
    )
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
    await CreateEvent(uow_factory).execute(
        CreateEventCommand(
            space_id=personal.id,
            title="Explore Kairos",
            starts_at=tomorrow,
            ends_at=tomorrow + timedelta(hours=1),
            description="Open each app and try the chatbot in the bottom right.",
        )
    )
