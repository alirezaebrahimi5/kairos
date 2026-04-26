from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, status
from pydantic import BaseModel, Field

from app.application.docs.dto import DocDTO
from app.application.docs.use_cases import (
    CreateDoc,
    CreateDocCommand,
    DeleteDoc,
    GetDoc,
    ListDocs,
    UpdateDoc,
    UpdateDocCommand,
)
from app.application.shared.pagination import Page
from app.interfaces.api.dependencies import (
    get_create_doc,
    get_delete_doc,
    get_doc,
    get_list_docs,
    get_update_doc,
)
from app.interfaces.api.etag import attach_etag
from app.interfaces.api.v1.schemas import PaginatedResponse, PaginationMeta

router = APIRouter(prefix="/docs", tags=["docs"])


class DocResponse(BaseModel):
    id: UUID
    space_id: UUID
    title: str
    content: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dto(cls, dto: DocDTO) -> "DocResponse":
        return cls(**dto.__dict__)


class CreateDocRequest(BaseModel):
    space_id: UUID
    title: str = Field(min_length=1, max_length=160)
    content: str = ""
    id: UUID | None = None


class UpdateDocRequest(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    content: str | None = None


@router.get("", response_model=PaginatedResponse[DocResponse])
async def list_docs(
    space_id: UUID,
    search: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    uc: ListDocs = Depends(get_list_docs),
) -> PaginatedResponse[DocResponse]:
    page = await uc.execute(
        space_id=space_id,
        search=search,
        page=Page.of(limit, offset),
    )
    return PaginatedResponse[DocResponse](
        items=[DocResponse.from_dto(d) for d in page.items],
        pagination=PaginationMeta(limit=page.page.limit, offset=page.page.offset, total=page.total),
    )


@router.post("", response_model=DocResponse, status_code=status.HTTP_201_CREATED)
async def create_doc(
    request: CreateDocRequest,
    response: Response,
    uc: CreateDoc = Depends(get_create_doc),
) -> DocResponse:
    dto = await uc.execute(CreateDocCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return DocResponse.from_dto(dto)


@router.get("/{doc_id}", response_model=DocResponse)
async def get_doc_by_id(
    doc_id: UUID,
    response: Response,
    uc: GetDoc = Depends(get_doc),
) -> DocResponse:
    dto = await uc.execute(doc_id)
    attach_etag(response, dto.updated_at)
    return DocResponse.from_dto(dto)


@router.patch("/{doc_id}", response_model=DocResponse)
async def update_doc(
    doc_id: UUID,
    request: UpdateDocRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateDoc = Depends(get_update_doc),
) -> DocResponse:
    dto = await uc.execute(
        UpdateDocCommand(
            doc_id=doc_id,
            if_match=if_match,
            **request.model_dump(exclude_none=True),
        )
    )
    attach_etag(response, dto.updated_at)
    return DocResponse.from_dto(dto)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_doc(doc_id: UUID, uc: DeleteDoc = Depends(get_delete_doc)) -> None:
    await uc.execute(doc_id)
