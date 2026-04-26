from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.mail.entities import Mail


@dataclass(frozen=True)
class MailDTO:
    id: UUID
    space_id: UUID
    folder: str
    sender: str
    recipient: str
    subject: str
    body: str
    read: bool
    starred: bool
    sent_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, mail: Mail) -> "MailDTO":
        return cls(
            id=mail.id,
            space_id=mail.space_id,
            folder=mail.folder.value,
            sender=mail.sender,
            recipient=mail.recipient,
            subject=mail.subject,
            body=mail.body,
            read=mail.read,
            starred=mail.starred,
            sent_at=mail.sent_at,
            updated_at=mail.updated_at,
        )
