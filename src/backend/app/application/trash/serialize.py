"""Shape entities into JSON payloads and back for the trash workflow.

Payloads use string uuids and ISO datetimes so they survive a JSON
round-trip through SQLite's ``JSON`` column. Each ``dump_*`` produces
the dict that will live inside ``TrashedItem.payload``; each
``load_*`` rebuilds the matching domain entity.

This module is the only place that knows the trash wire-shape per
bounded context. Use case code stays free of serialization details.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from app.domain.calendar.entities import CalendarEvent
from app.domain.docs.entities import Doc
from app.domain.drive.entities import DriveItem, DriveKind
from app.domain.notes.entities import Note
from app.domain.sheets.entities import Sheet
from app.domain.slides.entities import Slide, SlideDeck


def _iso(d: datetime) -> str:
    return d.isoformat()


def _parse_dt(raw: Any) -> datetime:
    if isinstance(raw, datetime):
        return raw
    return datetime.fromisoformat(str(raw))


def _uid(raw: Any) -> UUID:
    return raw if isinstance(raw, UUID) else UUID(str(raw))


# ───── Docs ────────────────────────────────────────────────────────


def dump_doc(doc: Doc) -> dict[str, Any]:
    return {
        "id": str(doc.id),
        "space_id": str(doc.space_id),
        "title": doc.title,
        "content": doc.content,
        "created_at": _iso(doc.created_at),
        "updated_at": _iso(doc.updated_at),
    }


def load_doc(payload: dict[str, Any]) -> Doc:
    return Doc(
        id=_uid(payload["id"]),
        space_id=_uid(payload["space_id"]),
        title=str(payload.get("title") or "Untitled"),
        content=str(payload.get("content") or ""),
        created_at=_parse_dt(payload["created_at"]),
        updated_at=_parse_dt(payload["updated_at"]),
    )


# ───── Notes ───────────────────────────────────────────────────────


def dump_note(note: Note) -> dict[str, Any]:
    return {
        "id": str(note.id),
        "space_id": str(note.space_id),
        "title": note.title,
        "body": note.body,
        "tags": list(note.tags),
        "pinned": bool(note.pinned),
        "created_at": _iso(note.created_at),
        "updated_at": _iso(note.updated_at),
    }


def load_note(payload: dict[str, Any]) -> Note:
    return Note(
        id=_uid(payload["id"]),
        space_id=_uid(payload["space_id"]),
        title=str(payload.get("title") or "Untitled note"),
        body=str(payload.get("body") or ""),
        tags=list(payload.get("tags") or []),
        pinned=bool(payload.get("pinned") or False),
        created_at=_parse_dt(payload["created_at"]),
        updated_at=_parse_dt(payload["updated_at"]),
    )


# ───── Events ──────────────────────────────────────────────────────


def dump_event(event: CalendarEvent) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "space_id": str(event.space_id),
        "title": event.title,
        "description": event.description,
        "location": event.location,
        "starts_at": _iso(event.starts_at),
        "ends_at": _iso(event.ends_at),
        "color": event.color,
        "all_day": bool(event.all_day),
        "created_at": _iso(event.created_at),
        "updated_at": _iso(event.updated_at),
    }


def load_event(payload: dict[str, Any]) -> CalendarEvent:
    return CalendarEvent(
        id=_uid(payload["id"]),
        space_id=_uid(payload["space_id"]),
        title=str(payload.get("title") or "Untitled event"),
        description=str(payload.get("description") or ""),
        location=str(payload.get("location") or ""),
        starts_at=_parse_dt(payload["starts_at"]),
        ends_at=_parse_dt(payload["ends_at"]),
        color=str(payload.get("color") or "#1a73e8"),
        all_day=bool(payload.get("all_day") or False),
        created_at=_parse_dt(payload["created_at"]),
        updated_at=_parse_dt(payload["updated_at"]),
    )


# ───── Drive ───────────────────────────────────────────────────────


def dump_drive(item: DriveItem) -> dict[str, Any]:
    return {
        "id": str(item.id),
        "space_id": str(item.space_id),
        "parent_id": str(item.parent_id) if item.parent_id is not None else None,
        "kind": item.kind.value,
        "name": item.name,
        "mime_type": item.mime_type,
        "content": item.content,
        "created_at": _iso(item.created_at),
        "updated_at": _iso(item.updated_at),
    }


def load_drive(payload: dict[str, Any]) -> DriveItem:
    parent_raw = payload.get("parent_id")
    parent_id = _uid(parent_raw) if parent_raw else None
    return DriveItem(
        id=_uid(payload["id"]),
        space_id=_uid(payload["space_id"]),
        parent_id=parent_id,
        kind=DriveKind(str(payload.get("kind") or "file")),
        name=str(payload.get("name") or "Untitled"),
        mime_type=str(payload.get("mime_type") or "text/plain"),
        content=str(payload.get("content") or ""),
        created_at=_parse_dt(payload["created_at"]),
        updated_at=_parse_dt(payload["updated_at"]),
    )


# ───── Sheets ──────────────────────────────────────────────────────


def dump_sheet(sheet: Sheet) -> dict[str, Any]:
    return {
        "id": str(sheet.id),
        "space_id": str(sheet.space_id),
        "title": sheet.title,
        "rows": int(sheet.rows),
        "cols": int(sheet.cols),
        "cells": dict(sheet.cells),
        "created_at": _iso(sheet.created_at),
        "updated_at": _iso(sheet.updated_at),
    }


def load_sheet(payload: dict[str, Any]) -> Sheet:
    return Sheet(
        id=_uid(payload["id"]),
        space_id=_uid(payload["space_id"]),
        title=str(payload.get("title") or "Untitled sheet"),
        rows=int(payload.get("rows") or 12),
        cols=int(payload.get("cols") or 6),
        cells=dict(payload.get("cells") or {}),
        created_at=_parse_dt(payload["created_at"]),
        updated_at=_parse_dt(payload["updated_at"]),
    )


# ───── Decks ───────────────────────────────────────────────────────


def dump_deck(deck: SlideDeck) -> dict[str, Any]:
    return {
        "id": str(deck.id),
        "space_id": str(deck.space_id),
        "title": deck.title,
        "slides": [
            {
                "id": str(s.id),
                "title": s.title,
                "body": s.body,
                "background": s.background,
                "order": int(s.order),
            }
            for s in deck.slides
        ],
        "created_at": _iso(deck.created_at),
        "updated_at": _iso(deck.updated_at),
    }


def load_deck(payload: dict[str, Any]) -> SlideDeck:
    slides = [
        Slide(
            id=_uid(s["id"]),
            title=str(s.get("title") or ""),
            body=str(s.get("body") or ""),
            background=str(s.get("background") or "#ffffff"),
            order=int(s.get("order") or 0),
        )
        for s in (payload.get("slides") or [])
    ]
    return SlideDeck(
        id=_uid(payload["id"]),
        space_id=_uid(payload["space_id"]),
        title=str(payload.get("title") or "Untitled deck"),
        slides=slides,
        created_at=_parse_dt(payload["created_at"]),
        updated_at=_parse_dt(payload["updated_at"]),
    )
