from __future__ import annotations

from typing import Protocol
from uuid import UUID

from app.domain.docs.entities import Doc


class DocRepository(Protocol):
    async def add(self, doc: Doc) -> None: ...
    async def get(self, doc_id: UUID) -> Doc | None: ...
    async def list_for_space(
        self,
        space_id: UUID,
        *,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Doc], int]: ...
    async def update(self, doc: Doc) -> None: ...
    async def delete(self, doc_id: UUID) -> None: ...
