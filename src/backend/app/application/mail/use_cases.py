from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.application.mail.dto import MailDTO
from app.application.mail.providers import EmailProvider, NullEmailProvider, OutboundEmail
from app.application.shared.pagination import Page, Paginated
from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.domain.mail.entities import Mail, MailFolder
from app.domain.mail.errors import InvalidMailFolderError, MailNotFoundError
from app.domain.shared.ids import resolve_id
from app.domain.spaces.errors import SpaceNotFoundError


def _parse_folder(value: str | None) -> MailFolder | None:
    if value is None:
        return None
    try:
        return MailFolder(value)
    except ValueError as exc:
        raise InvalidMailFolderError(f"Unknown mail folder {value!r}.") from exc


@dataclass(frozen=True)
class DraftMailCommand:
    space_id: UUID
    sender: str
    recipient: str
    subject: str
    body: str = ""
    id: UUID | None = None


@dataclass(frozen=True)
class SendMailCommand:
    space_id: UUID
    sender: str
    recipient: str
    subject: str
    body: str = ""
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateMailCommand:
    mail_id: UUID
    subject: str | None = None
    body: str | None = None
    recipient: str | None = None
    read: bool | None = None
    starred: bool | None = None
    folder: str | None = None
    if_match: str | None = None


class DraftMail:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: DraftMailCommand) -> MailDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            mail_id = resolve_id(command.id)
            existing = await uow.mail.get(mail_id)
            if existing is not None:
                return MailDTO.from_entity(existing)
            mail = Mail.new_draft(
                id=mail_id,
                space_id=command.space_id,
                sender=command.sender,
                recipient=command.recipient,
                subject=command.subject,
                body=command.body,
            )
            await uow.mail.add(mail)
            await uow.commit()
            return MailDTO.from_entity(mail)


class SendMail:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        email_provider: EmailProvider | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._provider = email_provider or NullEmailProvider()

    async def execute(self, command: SendMailCommand) -> MailDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            mail_id = resolve_id(command.id)
            existing = await uow.mail.get(mail_id)
            if existing is not None:
                return MailDTO.from_entity(existing)
            mail = Mail.new_draft(
                id=mail_id,
                space_id=command.space_id,
                sender=command.sender,
                recipient=command.recipient,
                subject=command.subject,
                body=command.body,
            )
            mail.send()
            await uow.mail.add(mail)
            await uow.commit()
        # Outbound delivery happens after the DB commit so a local
        # "sent" record exists even if the provider explodes; the
        # provider itself logs + raises on hard failures.
        try:
            await self._provider.send(
                OutboundEmail(
                    sender=command.sender,
                    recipient=command.recipient,
                    subject=command.subject,
                    body=command.body,
                )
            )
        except Exception:  # noqa: BLE001 — provider errors must not lose the record
            import logging
            logging.getLogger(__name__).exception(
                "Outbound email delivery failed (local copy is saved).",
                extra={"mail_id": str(mail_id)},
            )
        return MailDTO.from_entity(mail)


class UpdateMail:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: UpdateMailCommand) -> MailDTO:
        async with self._uow_factory() as uow:
            mail = await uow.mail.get(command.mail_id)
            if mail is None:
                raise MailNotFoundError("Mail was not found.")
            ensure_unmodified(command.if_match, mail.updated_at)
            mail.edit_draft(
                recipient=command.recipient,
                subject=command.subject,
                body=command.body,
            )
            if command.read is not None:
                mail.mark_read(command.read)
            if command.starred is not None and command.starred != mail.starred:
                mail.toggle_star()
            if command.folder is not None:
                folder = _parse_folder(command.folder)
                assert folder is not None
                mail.move(folder)
            await uow.mail.update(mail)
            await uow.commit()
            return MailDTO.from_entity(mail)


class DeleteMail:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, mail_id: UUID) -> None:
        async with self._uow_factory() as uow:
            mail = await uow.mail.get(mail_id)
            if mail is None:
                raise MailNotFoundError("Mail was not found.")
            if mail.folder is MailFolder.TRASH:
                await uow.mail.delete(mail_id)
            else:
                mail.move(MailFolder.TRASH)
                await uow.mail.update(mail)
            await uow.commit()


class ListMail:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(
        self,
        *,
        space_id: UUID,
        folder: str | None = None,
        starred: bool | None = None,
        search: str | None = None,
        page: Page | None = None,
    ) -> Paginated[MailDTO]:
        page = page or Page()
        async with self._uow_factory() as uow:
            mails, total = await uow.mail.list_for_space(
                space_id,
                folder=_parse_folder(folder),
                starred=starred,
                search=search,
                limit=page.limit,
                offset=page.offset,
            )
            return Paginated(
                items=[MailDTO.from_entity(m) for m in mails],
                total=total,
                page=page,
            )


class GetMail:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, mail_id: UUID) -> MailDTO:
        async with self._uow_factory() as uow:
            mail = await uow.mail.get(mail_id)
            if mail is None:
                raise MailNotFoundError("Mail was not found.")
            return MailDTO.from_entity(mail)
