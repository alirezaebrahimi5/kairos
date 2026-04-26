"""SQLAlchemy ORM models for every Kairos bounded context.

Models live in the infrastructure layer and are kept intentionally
close to the database: repositories translate between these rows and
domain entities so the application/domain layers never see SQLAlchemy.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, TypeDecorator
from sqlalchemy.orm import Mapped, mapped_column

from app.infrastructure.db.base import Base


class GUID(TypeDecorator[UUID]):
    """Portable UUID column: stores as 32-char hex string in SQLite/Postgres."""

    impl = String(36)
    cache_ok = True

    def process_bind_param(self, value: UUID | None, dialect: object) -> str | None:
        if value is None:
            return None
        if isinstance(value, UUID):
            return str(value)
        return str(UUID(str(value)))

    def process_result_value(self, value: str | None, dialect: object) -> UUID | None:
        if value is None:
            return None
        return UUID(value)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    email: Mapped[str] = mapped_column(String(200), nullable=False, unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(400), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class AuthSessionRow(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # sha256 hex of the raw cookie value — never the value itself.
    token_hash: Mapped[str] = mapped_column(
        String(64), nullable=False, unique=True, index=True
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )


class SpaceRow(Base):
    __tablename__ = "spaces"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    emoji: Mapped[str] = mapped_column(String(8), nullable=False, default="🏡")
    color: Mapped[str] = mapped_column(String(16), nullable=False, default="#1a73e8")
    # Nullable for backward compatibility with rows created before auth shipped.
    owner_id: Mapped[UUID | None] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DocRow(Base):
    __tablename__ = "docs"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )


class NoteRow(Base):
    __tablename__ = "notes"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    tags: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    pinned: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )


class EventRow(Base):
    __tablename__ = "events"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    location: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    color: Mapped[str] = mapped_column(String(16), nullable=False, default="#1a73e8")
    all_day: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DriveRow(Base):
    __tablename__ = "drive_items"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_id: Mapped[UUID | None] = mapped_column(
        GUID(), ForeignKey("drive_items.id", ondelete="CASCADE"), nullable=True, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False, default="text/plain")
    # Legacy inline text content — kept for backward compat with the
    # pre-ObjectStore world. New binary files point to ``storage_key``
    # and leave ``content`` empty.
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    storage_key: Mapped[str | None] = mapped_column(String(400), nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class MailRow(Base):
    __tablename__ = "mails"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    folder: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    sender: Mapped[str] = mapped_column(String(200), nullable=False)
    recipient: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False, default="")
    read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    starred: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SheetRow(Base):
    __tablename__ = "sheets"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    rows: Mapped[int] = mapped_column(Integer, nullable=False)
    cols: Mapped[int] = mapped_column(Integer, nullable=False)
    cells: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class DeckRow(Base):
    __tablename__ = "decks"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slides: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ObjectTypeRow(Base):
    """Anytype-style user-defined *type*.

    ``fields`` is a JSON list of
    ``{name, kind, label?, options?, relation_type_id?, required?}``. We
    persist the schema alongside the type (rather than a ``fields`` table)
    because schemas are read in lockstep with the type itself and never
    queried independently — the extra join would cost more than it saves.
    """

    __tablename__ = "object_types"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    emoji: Mapped[str] = mapped_column(String(8), nullable=False, default="🧩")
    fields: Mapped[list[dict[str, object]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class ObjectRecordRow(Base):
    __tablename__ = "object_records"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    type_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("object_types.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    properties: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )


class TrashRow(Base):
    """Uniform soft-delete table.

    Every bounded context (except Mail, which already has its own trash
    folder) serializes the deleted entity into ``payload`` and inserts
    one row here instead of hard-deleting. Restore pulls the row back
    out, rehydrates the payload into a domain entity and calls
    ``repo.add(...)`` on the original table.
    """

    __tablename__ = "trash_items"

    id: Mapped[UUID] = mapped_column(GUID(), primary_key=True)
    space_id: Mapped[UUID] = mapped_column(
        GUID(), ForeignKey("spaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    entity_id: Mapped[UUID] = mapped_column(GUID(), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    payload: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    deleted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )
