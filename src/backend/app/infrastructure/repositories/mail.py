from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.mail.ports import MailRepository
from app.domain.mail.entities import Mail, MailFolder
from app.infrastructure.db.models import MailRow
from app.infrastructure.search import SearchIndex


class SqlAlchemyMailRepository(MailRepository):
    KIND = "mail"

    def __init__(self, session: AsyncSession, search_index: SearchIndex | None = None) -> None:
        self._session = session
        self._index = search_index

    def _index_body(self, mail: Mail) -> str:
        return " ".join(p for p in (mail.body, mail.sender, mail.recipient) if p)

    @staticmethod
    def _to_domain(row: MailRow) -> Mail:
        return Mail(
            id=row.id,
            space_id=row.space_id,
            folder=MailFolder(row.folder),
            sender=row.sender,
            recipient=row.recipient,
            subject=row.subject,
            body=row.body,
            read=row.read,
            starred=row.starred,
            sent_at=row.sent_at,
            updated_at=row.updated_at,
        )

    async def add(self, mail: Mail) -> None:
        self._session.add(
            MailRow(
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
        )
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=mail.id,
                space_id=mail.space_id,
                title=mail.subject or "(no subject)",
                body=self._index_body(mail),
            )

    async def get(self, mail_id: UUID) -> Mail | None:
        row = await self._session.get(MailRow, mail_id)
        return self._to_domain(row) if row is not None else None

    async def list_for_space(
        self,
        space_id: UUID,
        *,
        folder: MailFolder | None = None,
        starred: bool | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[Mail], int]:
        stmt = select(MailRow).where(MailRow.space_id == space_id)
        if folder is not None:
            stmt = stmt.where(MailRow.folder == folder.value)
        if starred is not None:
            stmt = stmt.where(MailRow.starred.is_(starred))
        if search:
            pattern = f"%{search.lower()}%"
            stmt = stmt.where(
                or_(
                    func.lower(MailRow.subject).like(pattern),
                    func.lower(MailRow.body).like(pattern),
                    func.lower(MailRow.sender).like(pattern),
                    func.lower(MailRow.recipient).like(pattern),
                )
            )
        total = await self._session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = (
            await self._session.scalars(
                stmt.order_by(MailRow.sent_at.desc()).limit(limit).offset(offset)
            )
        ).all()
        return [self._to_domain(r) for r in rows], int(total)

    async def update(self, mail: Mail) -> None:
        row = await self._session.get(MailRow, mail.id)
        if row is None:
            return
        row.folder = mail.folder.value
        row.sender = mail.sender
        row.recipient = mail.recipient
        row.subject = mail.subject
        row.body = mail.body
        row.read = mail.read
        row.starred = mail.starred
        row.sent_at = mail.sent_at
        row.updated_at = mail.updated_at
        if self._index:
            await self._index.upsert(
                kind=self.KIND,
                entity_id=mail.id,
                space_id=mail.space_id,
                title=mail.subject or "(no subject)",
                body=self._index_body(mail),
            )

    async def delete(self, mail_id: UUID) -> None:
        row = await self._session.get(MailRow, mail_id)
        if row is not None:
            await self._session.delete(row)
        if self._index:
            await self._index.delete(kind=self.KIND, entity_id=mail_id)
