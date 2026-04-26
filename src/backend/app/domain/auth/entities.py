"""Auth entities — User and Session.

A ``User`` owns zero or more ``Space``s. A ``Session`` is a short-lived
server-side record whose primary key doubles as the cookie value the
client sends on every request; we never persist the raw value — it is
compared against its hash.

Password hashing and session-token generation live in the application
layer (``application/auth/passwords.py``) so the domain stays pure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.domain.auth.errors import InvalidEmailError


# Deliberately loose: we validate shape, not RFC 5322 compliance — we are
# not the authority on whether an email is real. Edge cases like quoted
# local-parts are worth nothing versus the complexity they add.
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

MIN_PASSWORD_LENGTH = 8
DEFAULT_SESSION_TTL = timedelta(days=30)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_email(raw: str) -> str:
    """Trim + lowercase. Raises ``InvalidEmailError`` for empty / malformed input."""
    value = (raw or "").strip().lower()
    if not value:
        raise InvalidEmailError("Email is required.")
    if not _EMAIL_RE.match(value):
        raise InvalidEmailError("Email is not valid.")
    return value


@dataclass
class User:
    id: UUID
    email: str
    password_hash: str
    name: str = ""
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    @classmethod
    def create(
        cls,
        *,
        id: UUID,
        email: str,
        password_hash: str,
        name: str = "",
    ) -> "User":
        return cls(
            id=id,
            email=normalize_email(email),
            password_hash=password_hash,
            name=name.strip(),
        )

    def rename(self, name: str) -> None:
        self.name = name.strip()
        self.updated_at = _utcnow()

    def change_password(self, new_hash: str) -> None:
        self.password_hash = new_hash
        self.updated_at = _utcnow()


@dataclass
class Session:
    """Server-side session record.

    ``token_hash`` is compared against ``sha256(cookie_value)`` — the raw
    token is only ever held in memory by the caller who minted it. The
    ``id`` is an opaque UUID primary key, not the cookie value.
    """

    id: UUID
    user_id: UUID
    token_hash: str
    expires_at: datetime
    created_at: datetime = field(default_factory=_utcnow)
    last_seen_at: datetime = field(default_factory=_utcnow)

    def is_expired(self, *, now: datetime | None = None) -> bool:
        return (now or _utcnow()) >= self.expires_at

    def touch(self) -> None:
        self.last_seen_at = _utcnow()

    @classmethod
    def create(
        cls,
        *,
        id: UUID,
        user_id: UUID,
        token_hash: str,
        ttl: timedelta = DEFAULT_SESSION_TTL,
    ) -> "Session":
        return cls(
            id=id,
            user_id=user_id,
            token_hash=token_hash,
            expires_at=_utcnow() + ttl,
        )
