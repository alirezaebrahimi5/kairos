"""AccountConnection — a user-configured link to an external provider.

This entity exists primarily for the settings UI: it describes *what*
is wired up (an SMTP server, an IMAP mailbox, a CalDAV collection) so
the frontend can show "✓ Outbound email via smtp.fastmail.com". The
actual secrets live in environment variables, not the database — only
non-sensitive metadata is stored here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID

from app.domain.shared.ids import new_id


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AccountKind(str, Enum):
    SMTP = "smtp"
    IMAP = "imap"
    CALDAV = "caldav"


@dataclass
class AccountConnection:
    kind: AccountKind
    label: str
    server: str
    username: str = ""
    enabled: bool = True
    id: UUID = field(default_factory=new_id)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)
