from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Response, status
from pydantic import BaseModel, Field

from app.application.mail.dto import MailDTO
from app.application.mail.use_cases import (
    DeleteMail,
    DraftMail,
    DraftMailCommand,
    GetMail,
    ListMail,
    SendMail,
    SendMailCommand,
    UpdateMail,
    UpdateMailCommand,
)
from app.application.shared.pagination import Page
from app.interfaces.api.dependencies import (
    get_delete_mail,
    get_draft_mail,
    get_list_mail,
    get_mail,
    get_send_mail,
    get_update_mail,
)
from app.interfaces.api.etag import attach_etag
from app.interfaces.api.v1.schemas import PaginatedResponse, PaginationMeta

router = APIRouter(prefix="/mail", tags=["mail"])


class MailResponse(BaseModel):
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
    def from_dto(cls, dto: MailDTO) -> "MailResponse":
        return cls(**dto.__dict__)


class DraftMailRequest(BaseModel):
    space_id: UUID
    sender: str = Field(max_length=200)
    recipient: str = Field(max_length=200)
    subject: str = Field(default="", max_length=200)
    body: str = ""
    id: UUID | None = None


class SendMailRequest(BaseModel):
    space_id: UUID
    sender: str = Field(max_length=200)
    recipient: str = Field(max_length=200)
    subject: str = Field(default="", max_length=200)
    body: str = ""
    id: UUID | None = None


class UpdateMailRequest(BaseModel):
    subject: str | None = None
    body: str | None = None
    recipient: str | None = None
    read: bool | None = None
    starred: bool | None = None
    folder: str | None = None


@router.get("", response_model=PaginatedResponse[MailResponse])
async def list_mail(
    space_id: UUID,
    folder: str | None = None,
    starred: bool | None = None,
    search: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    uc: ListMail = Depends(get_list_mail),
) -> PaginatedResponse[MailResponse]:
    page = await uc.execute(
        space_id=space_id,
        folder=folder,
        starred=starred,
        search=search,
        page=Page.of(limit, offset),
    )
    return PaginatedResponse[MailResponse](
        items=[MailResponse.from_dto(m) for m in page.items],
        pagination=PaginationMeta(limit=page.page.limit, offset=page.page.offset, total=page.total),
    )


@router.post("/drafts", response_model=MailResponse, status_code=status.HTTP_201_CREATED)
async def draft_mail(
    request: DraftMailRequest,
    response: Response,
    uc: DraftMail = Depends(get_draft_mail),
) -> MailResponse:
    dto = await uc.execute(DraftMailCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return MailResponse.from_dto(dto)


@router.post("/send", response_model=MailResponse, status_code=status.HTTP_201_CREATED)
async def send_mail(
    request: SendMailRequest,
    response: Response,
    uc: SendMail = Depends(get_send_mail),
) -> MailResponse:
    dto = await uc.execute(SendMailCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return MailResponse.from_dto(dto)


@router.get("/{mail_id}", response_model=MailResponse)
async def get_mail_by_id(
    mail_id: UUID,
    response: Response,
    uc: GetMail = Depends(get_mail),
) -> MailResponse:
    dto = await uc.execute(mail_id)
    attach_etag(response, dto.updated_at)
    return MailResponse.from_dto(dto)


@router.patch("/{mail_id}", response_model=MailResponse)
async def update_mail(
    mail_id: UUID,
    request: UpdateMailRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateMail = Depends(get_update_mail),
) -> MailResponse:
    dto = await uc.execute(
        UpdateMailCommand(
            mail_id=mail_id,
            if_match=if_match,
            **request.model_dump(exclude_none=True),
        )
    )
    attach_etag(response, dto.updated_at)
    return MailResponse.from_dto(dto)


@router.delete("/{mail_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mail(mail_id: UUID, uc: DeleteMail = Depends(get_delete_mail)) -> None:
    await uc.execute(mail_id)
