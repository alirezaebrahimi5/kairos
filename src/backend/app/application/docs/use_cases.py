from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.application.docs.dto import DocDTO
from app.application.shared.pagination import Page, Paginated
from app.application.shared.preconditions import ensure_unmodified
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.application.trash.use_cases import trash_doc
from app.domain.docs.entities import Doc
from app.domain.docs.errors import DocNotFoundError
from app.domain.shared.ids import resolve_id
from app.domain.spaces.errors import SpaceNotFoundError


@dataclass(frozen=True)
class CreateDocCommand:
    space_id: UUID
    title: str
    content: str = ""
    id: UUID | None = None


@dataclass(frozen=True)
class UpdateDocCommand:
    doc_id: UUID
    title: str | None = None
    content: str | None = None
    if_match: str | None = None


class CreateDoc:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: CreateDocCommand) -> DocDTO:
        async with self._uow_factory() as uow:
            if await uow.spaces.get(command.space_id) is None:
                raise SpaceNotFoundError("Space was not found.")
            doc_id = resolve_id(command.id)
            existing = await uow.docs.get(doc_id)
            if existing is not None:
                return DocDTO.from_entity(existing)
            doc = Doc.create(
                id=doc_id,
                space_id=command.space_id,
                title=command.title,
                content=command.content,
            )
            await uow.docs.add(doc)
            await uow.commit()
            return DocDTO.from_entity(doc)


class UpdateDoc:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: UpdateDocCommand) -> DocDTO:
        async with self._uow_factory() as uow:
            doc = await uow.docs.get(command.doc_id)
            if doc is None:
                raise DocNotFoundError("Document was not found.")
            ensure_unmodified(command.if_match, doc.updated_at)
            doc.edit(title=command.title, content=command.content)
            await uow.docs.update(doc)
            await uow.commit()
            return DocDTO.from_entity(doc)


class DeleteDoc:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, doc_id: UUID) -> None:
        async with self._uow_factory() as uow:
            doc = await uow.docs.get(doc_id)
            if doc is None:
                raise DocNotFoundError("Document was not found.")
            await trash_doc(uow, doc.space_id, doc)
            await uow.docs.delete(doc_id)
            await uow.commit()


class ListDocs:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(
        self,
        *,
        space_id: UUID,
        search: str | None = None,
        page: Page | None = None,
    ) -> Paginated[DocDTO]:
        page = page or Page()
        async with self._uow_factory() as uow:
            docs, total = await uow.docs.list_for_space(
                space_id,
                search=search,
                limit=page.limit,
                offset=page.offset,
            )
            return Paginated(items=[DocDTO.from_entity(d) for d in docs], total=total, page=page)


class GetDoc:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, doc_id: UUID) -> DocDTO:
        async with self._uow_factory() as uow:
            doc = await uow.docs.get(doc_id)
            if doc is None:
                raise DocNotFoundError("Document was not found.")
            return DocDTO.from_entity(doc)
