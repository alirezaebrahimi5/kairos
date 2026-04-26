"""Rule-based intent router for the Kairos chatbot.

The chat endpoint passes the user message and active space id in. This
module parses the message into a series of ``Intent`` objects that
reference application use cases. The route layer actually executes the
use cases and renders a reply — that keeps the parsing side-effect
free and easy to unit test.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from enum import Enum
from typing import Any


class IntentKind(str, Enum):
    CREATE_DOC = "create_doc"
    LIST_DOCS = "list_docs"
    CREATE_NOTE = "create_note"
    LIST_NOTES = "list_notes"
    CREATE_EVENT = "create_event"
    LIST_EVENTS = "list_events"
    CREATE_SHEET = "create_sheet"
    CREATE_DECK = "create_deck"
    SEND_MAIL = "send_mail"
    LIST_MAIL = "list_mail"
    SUMMARIZE = "summarize"
    HELP = "help"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Intent:
    kind: IntentKind
    args: dict[str, Any] = field(default_factory=dict)


_MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9,
    "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}


def _strip_trailing_punct(value: str) -> str:
    return value.strip().rstrip(" ,.;:!?\"'")


def _parse_time(text: str) -> tuple[int, int] | None:
    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", text, flags=re.IGNORECASE)
    if not match:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2) or 0)
    suffix = (match.group(3) or "").lower()
    if suffix == "pm" and hour < 12:
        hour += 12
    elif suffix == "am" and hour == 12:
        hour = 0
    if not (0 <= hour < 24) or not (0 <= minute < 60):
        return None
    return hour, minute


def _parse_when(message: str, now: datetime) -> datetime | None:
    lowered = message.lower()
    base: datetime | None = None
    if "today" in lowered:
        base = now.replace(hour=0, minute=0, second=0, microsecond=0)
    elif "tomorrow" in lowered:
        base = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    else:
        weekday_match = re.search(
            r"\b(?:on\s+)?(?:next\s+)?"
            r"(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b",
            lowered,
        )
        if weekday_match:
            target = [
                "monday", "tuesday", "wednesday", "thursday",
                "friday", "saturday", "sunday",
            ].index(weekday_match.group(1))
            delta = (target - now.weekday()) % 7
            if delta == 0 or "next" in lowered:
                delta = delta or 7
            base = (now + timedelta(days=delta)).replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            date_match = re.search(
                r"\b([a-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?(?:\s*,?\s*(\d{4}))?\b",
                lowered,
            )
            if date_match and date_match.group(1) in _MONTHS:
                month = _MONTHS[date_match.group(1)]
                day = int(date_match.group(2))
                year = int(date_match.group(3)) if date_match.group(3) else now.year
                try:
                    base = datetime(year, month, day, tzinfo=now.tzinfo)
                except ValueError:
                    base = None

    if base is None:
        return None

    t = _parse_time(lowered)
    if t is not None:
        base = base.replace(hour=t[0], minute=t[1])
    else:
        base = base.replace(hour=9, minute=0)
    return base


def _extract_quoted(message: str) -> str | None:
    match = re.search(r"[\"“‘']([^\"”’']+)[\"”’']", message)
    if match:
        return match.group(1).strip()
    return None


def _extract_named(message: str, keywords: tuple[str, ...]) -> str | None:
    quoted = _extract_quoted(message)
    if quoted:
        return quoted
    for kw in keywords:
        pattern = re.compile(rf"\b{kw}\s+(.+)", flags=re.IGNORECASE)
        match = pattern.search(message)
        if match:
            return _strip_trailing_punct(match.group(1))
    return None


def route(message: str, *, now: datetime | None = None) -> Intent:
    """Parse a natural-language ``message`` into a single ``Intent``."""
    now = now or datetime.now(timezone.utc)
    text = message.strip()
    lowered = text.lower()

    if not text:
        return Intent(IntentKind.UNKNOWN)

    if any(phrase in lowered for phrase in ("help", "what can you do", "commands")):
        return Intent(IntentKind.HELP)

    if re.search(r"\b(summary|summarize|overview|what.?s going on)\b", lowered):
        return Intent(IntentKind.SUMMARIZE)

    if re.search(r"\b(send|email|mail)\s+([\w.+-]+@[\w-]+\.[\w.-]+)\b", lowered):
        email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
        subject = _extract_named(text, ("subject", "about", "regarding")) or "Quick note"
        body = _extract_named(text, ("saying", "body", "message")) or ""
        if email_match:
            return Intent(
                IntentKind.SEND_MAIL,
                {"recipient": email_match.group(0), "subject": subject, "body": body},
            )

    if re.search(r"\b(inbox|show.+mail|list.+mail|my mail)\b", lowered):
        return Intent(IntentKind.LIST_MAIL, {"folder": "inbox"})

    if re.search(r"\bcreate|new|add|make\b", lowered):
        if "sheet" in lowered or "spreadsheet" in lowered:
            title = _extract_named(text, ("called", "named", "titled", "sheet")) or "New sheet"
            return Intent(IntentKind.CREATE_SHEET, {"title": title})

        if "deck" in lowered or "slide" in lowered or "presentation" in lowered:
            title = _extract_named(text, ("called", "named", "titled", "deck", "presentation")) or "New deck"
            return Intent(IntentKind.CREATE_DECK, {"title": title})

        if "doc" in lowered or "document" in lowered:
            title = _extract_named(text, ("called", "named", "titled", "doc", "document")) or "Untitled doc"
            return Intent(IntentKind.CREATE_DOC, {"title": title})

        if "note" in lowered:
            title = _extract_named(text, ("called", "named", "titled", "note")) or "Untitled note"
            tags = re.findall(r"#(\w+)", text)
            return Intent(IntentKind.CREATE_NOTE, {"title": title, "tags": tags})

        if "event" in lowered or "meeting" in lowered or "reminder" in lowered:
            raw_title = _extract_named(text, ("called", "named", "titled", "event", "meeting", "reminder"))
            cleaned = raw_title
            if cleaned:
                cleaned = re.sub(
                    r"\b(today|tomorrow|next|on|at|this|"
                    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|"
                    r"january|february|march|april|may|june|july|august|september|october|november|december|"
                    r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b",
                    " ",
                    cleaned,
                    flags=re.IGNORECASE,
                )
                cleaned = re.sub(r"\b\d{1,2}(?::\d{2})?\s*(?:am|pm)?\b", " ", cleaned, flags=re.IGNORECASE)
                cleaned = re.sub(r"\s+", " ", cleaned).strip(" ,.-")
            starts_at = _parse_when(text, now)
            if starts_at is None:
                starts_at = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
            ends_at = starts_at + timedelta(hours=1)
            return Intent(
                IntentKind.CREATE_EVENT,
                {
                    "title": cleaned or raw_title or "New event",
                    "starts_at": starts_at.isoformat(),
                    "ends_at": ends_at.isoformat(),
                },
            )

    if re.search(r"\b(list|show|what are|my)\b", lowered):
        if "doc" in lowered:
            return Intent(IntentKind.LIST_DOCS)
        if "note" in lowered:
            return Intent(IntentKind.LIST_NOTES)
        if "event" in lowered or "calendar" in lowered or "schedule" in lowered:
            window = 7
            if "today" in lowered:
                window = 1
            if "week" in lowered:
                window = 7
            if "month" in lowered:
                window = 31
            return Intent(IntentKind.LIST_EVENTS, {"days": window})

    if re.search(r"^\s*(what|when)\s+is\s+on.+(today|tomorrow|week)", lowered):
        return Intent(IntentKind.LIST_EVENTS, {"days": 7})

    return Intent(IntentKind.UNKNOWN)


__all__ = ["Intent", "IntentKind", "route", "_parse_when"]
