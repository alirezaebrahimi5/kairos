from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from app.domain.docs.errors import InvalidDocTitleError

MAX_TITLE_LENGTH = 160


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Doc:
    id: UUID
    space_id: UUID
    title: str
    content: str = ""
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def _validate_title(self, title: str) -> str:
        normalized = title.strip() or "Untitled"
        if len(normalized) > MAX_TITLE_LENGTH:
            raise InvalidDocTitleError(
                f"Title must be at most {MAX_TITLE_LENGTH} characters.",
                details={"max_length": MAX_TITLE_LENGTH},
            )
        return normalized

    def rename(self, title: str) -> None:
        self.title = self._validate_title(title)
        self.updated_at = _utcnow()

    def edit(self, *, title: str | None = None, content: str | None = None) -> None:
        if title is not None:
            self.title = self._validate_title(title)
        if content is not None:
            self.content = content
        self.updated_at = _utcnow()

    @classmethod
    def create(cls, *, id: UUID, space_id: UUID, title: str, content: str = "") -> "Doc":
        doc = cls(id=id, space_id=space_id, title="Untitled", content=content)
        doc.rename(title)
        return doc
