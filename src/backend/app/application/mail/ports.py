from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.domain.mail.entities import Mail, MailFolder


class MailRepository(Protocol):
    async def add(self, mail: Mail) -> None: ...
    async def get(self, mail_id: UUID) -> Mail | None: ...
    async def list_for_space(
        self,
        space_id: UUID,
        *,
        folder: MailFolder | None = None,
        starred: bool | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Mail], int]: ...
    async def update(self, mail: Mail) -> None: ...
    async def delete(self, mail_id: UUID) -> None: ...
