"""Space domain entity.

A Space is the top-level container in Kairos. Every other piece of data
(documents, notes, events, files, mails, sheets, slides) belongs to
exactly one Space so users can cleanly separate e.g. *Personal* from
*Work*.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from app.domain.spaces.errors import InvalidSpaceNameError

MAX_NAME_LENGTH = 60


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Space:
    id: UUID
    name: str
    emoji: str = "🏡"
    color: str = "#1a73e8"
    # ``owner_id`` is the user who created the space. ``None`` means
    # "legacy / pre-auth": the row existed before auth shipped, or auth is
    # disabled via ``AUTH_ENABLED=false``. The application layer assigns
    # the current user on create; older rows are lazily backfilled by the
    # migration in ``infrastructure/db/startup.py``.
    owner_id: UUID | None = None
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def rename(self, new_name: str) -> None:
        normalized = new_name.strip()
        if not normalized:
            raise InvalidSpaceNameError("Space name cannot be empty.")
        if len(normalized) > MAX_NAME_LENGTH:
            raise InvalidSpaceNameError(
                f"Space name must be at most {MAX_NAME_LENGTH} characters.",
                details={"max_length": MAX_NAME_LENGTH},
            )
        self.name = normalized
        self.updated_at = _utcnow()

    def restyle(self, *, emoji: str | None = None, color: str | None = None) -> None:
        if emoji is not None:
            self.emoji = emoji
        if color is not None:
            self.color = color
        self.updated_at = _utcnow()

    @classmethod
    def create(
        cls,
        *,
        id: UUID,
        name: str,
        emoji: str = "🏡",
        color: str = "#1a73e8",
        owner_id: UUID | None = None,
    ) -> "Space":
        space = cls(id=id, name="temporary", emoji=emoji, color=color, owner_id=owner_id)
        space.rename(name)
        return space
