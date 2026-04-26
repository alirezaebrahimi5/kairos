from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from uuid import UUID

from app.domain.mail.errors import InvalidMailRecipientError


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class MailFolder(str, Enum):
    INBOX = "inbox"
    SENT = "sent"
    DRAFTS = "drafts"
    TRASH = "trash"


@dataclass
class Mail:
    id: UUID
    space_id: UUID
    folder: MailFolder
    sender: str
    recipient: str
    subject: str
    body: str = ""
    read: bool = False
    starred: bool = False
    sent_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def _touch(self) -> None:
        self.updated_at = _utcnow()

    def mark_read(self, read: bool = True) -> None:
        self.read = read
        self._touch()

    def toggle_star(self) -> None:
        self.starred = not self.starred
        self._touch()

    def move(self, folder: MailFolder) -> None:
        self.folder = folder
        self._touch()

    def edit_draft(
        self,
        *,
        recipient: str | None = None,
        subject: str | None = None,
        body: str | None = None,
    ) -> None:
        if recipient is not None:
            self.recipient = recipient
        if subject is not None:
            self.subject = subject
        if body is not None:
            self.body = body
        self._touch()

    def send(self) -> None:
        if "@" not in self.recipient:
            raise InvalidMailRecipientError("Recipient must look like an email address.")
        self.folder = MailFolder.SENT
        self.sent_at = _utcnow()
        self._touch()

    @classmethod
    def new_draft(
        cls,
        *,
        id: UUID,
        space_id: UUID,
        sender: str,
        recipient: str,
        subject: str,
        body: str = "",
    ) -> "Mail":
        return cls(
            id=id,
            space_id=space_id,
            folder=MailFolder.DRAFTS,
            sender=sender,
            recipient=recipient,
            subject=subject.strip() or "(no subject)",
            body=body,
            read=True,
        )

    @classmethod
    def new_incoming(
        cls,
        *,
        id: UUID,
        space_id: UUID,
        sender: str,
        recipient: str,
        subject: str,
        body: str = "",
    ) -> "Mail":
        return cls(
            id=id,
            space_id=space_id,
            folder=MailFolder.INBOX,
            sender=sender,
            recipient=recipient,
            subject=subject.strip() or "(no subject)",
            body=body,
            read=False,
        )
