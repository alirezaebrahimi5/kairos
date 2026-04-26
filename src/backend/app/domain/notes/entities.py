from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from app.domain.notes.errors import InvalidNoteTitleError

MAX_TITLE_LENGTH = 160
MAX_TAGS = 12


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _clean_tags(tags: list[str]) -> list[str]:
    seen: dict[str, None] = {}
    for tag in tags:
        cleaned = tag.strip().lower()
        if cleaned:
            seen.setdefault(cleaned, None)
    return list(seen.keys())[:MAX_TAGS]


@dataclass
class Note:
    id: UUID
    space_id: UUID
    title: str
    body: str = ""
    tags: list[str] = field(default_factory=list)
    pinned: bool = False
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def _validate_title(self, title: str) -> str:
        normalized = title.strip() or "Untitled note"
        if len(normalized) > MAX_TITLE_LENGTH:
            raise InvalidNoteTitleError(
                f"Note title must be at most {MAX_TITLE_LENGTH} characters.",
                details={"max_length": MAX_TITLE_LENGTH},
            )
        return normalized

    def edit(
        self,
        *,
        title: str | None = None,
        body: str | None = None,
        tags: list[str] | None = None,
        pinned: bool | None = None,
    ) -> None:
        if title is not None:
            self.title = self._validate_title(title)
        if body is not None:
            self.body = body
        if tags is not None:
            self.tags = _clean_tags(tags)
        if pinned is not None:
            self.pinned = pinned
        self.updated_at = _utcnow()

    @classmethod
    def create(
        cls,
        *,
        id: UUID,
        space_id: UUID,
        title: str,
        body: str = "",
        tags: list[str] | None = None,
    ) -> "Note":
        note = cls(
            id=id,
            space_id=space_id,
            title="Untitled note",
            body=body,
            tags=_clean_tags(tags or []),
        )
        note.edit(title=title)
        return note
