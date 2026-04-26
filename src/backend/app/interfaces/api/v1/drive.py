from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Response, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.application.drive.dto import DriveItemDTO
from app.application.drive.ports import ObjectStore
from app.application.drive.use_cases import (
    CreateFile,
    CreateFileCommand,
    CreateFolder,
    CreateFolderCommand,
    DeleteDriveItem,
    GetDriveItem,
    ListDrive,
    UpdateDriveItem,
    UpdateDriveItemCommand,
    UploadDriveFile,
    UploadFileCommand,
)
from app.domain.drive.errors import DriveItemNotFoundError
from app.infrastructure.storage import build_object_store
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory
from app.interfaces.api.dependencies import (
    get_create_file,
    get_create_folder,
    get_delete_drive,
    get_drive_item,
    get_list_drive,
    get_update_drive,
    get_upload_drive,
)
from app.interfaces.api.etag import attach_etag

router = APIRouter(prefix="/drive", tags=["drive"])

# Hard cap on request body size (32 MiB). Larger files should go through
# the presign flow so bytes never touch the FastAPI process.
MAX_UPLOAD_BYTES = 32 * 1024 * 1024


class DriveItemResponse(BaseModel):
    id: UUID
    space_id: UUID
    parent_id: UUID | None
    kind: str
    name: str
    mime_type: str
    size: int
    created_at: datetime
    updated_at: datetime
    content: str | None = None
    storage_backed: bool = False
    checksum_sha256: str | None = None

    @classmethod
    def from_dto(cls, dto: DriveItemDTO) -> "DriveItemResponse":
        return cls(**dto.__dict__)


def _get_object_store() -> ObjectStore:
    return build_object_store()


class CreateFolderRequest(BaseModel):
    space_id: UUID
    name: str = Field(min_length=1, max_length=160)
    parent_id: UUID | None = None
    id: UUID | None = None


class CreateFileRequest(BaseModel):
    space_id: UUID
    name: str = Field(min_length=1, max_length=160)
    parent_id: UUID | None = None
    content: str = ""
    mime_type: str = "text/plain"
    id: UUID | None = None


class UpdateDriveRequest(BaseModel):
    name: str | None = None
    parent_id: UUID | None = None
    move: bool = False
    content: str | None = None
    mime_type: str | None = None


@router.get("", response_model=list[DriveItemResponse])
async def list_drive(
    space_id: UUID,
    parent_id: UUID | None = None,
    uc: ListDrive = Depends(get_list_drive),
) -> list[DriveItemResponse]:
    items = await uc.execute(space_id=space_id, parent_id=parent_id)
    return [DriveItemResponse.from_dto(i) for i in items]


@router.post("/folders", response_model=DriveItemResponse, status_code=status.HTTP_201_CREATED)
async def create_folder(
    request: CreateFolderRequest,
    response: Response,
    uc: CreateFolder = Depends(get_create_folder),
) -> DriveItemResponse:
    dto = await uc.execute(CreateFolderCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return DriveItemResponse.from_dto(dto)


@router.post("/files", response_model=DriveItemResponse, status_code=status.HTTP_201_CREATED)
async def create_file(
    request: CreateFileRequest,
    response: Response,
    uc: CreateFile = Depends(get_create_file),
) -> DriveItemResponse:
    dto = await uc.execute(CreateFileCommand(**request.model_dump()))
    attach_etag(response, dto.updated_at)
    return DriveItemResponse.from_dto(dto)


@router.get("/{item_id}", response_model=DriveItemResponse)
async def get_item(
    item_id: UUID,
    response: Response,
    uc: GetDriveItem = Depends(get_drive_item),
) -> DriveItemResponse:
    dto = await uc.execute(item_id)
    attach_etag(response, dto.updated_at)
    return DriveItemResponse.from_dto(dto)


@router.patch("/{item_id}", response_model=DriveItemResponse)
async def update_item(
    item_id: UUID,
    request: UpdateDriveRequest,
    response: Response,
    if_match: str | None = Header(default=None, alias="If-Match"),
    uc: UpdateDriveItem = Depends(get_update_drive),
) -> DriveItemResponse:
    dto = await uc.execute(
        UpdateDriveItemCommand(
            item_id=item_id,
            if_match=if_match,
            **request.model_dump(),
        )
    )
    attach_etag(response, dto.updated_at)
    return DriveItemResponse.from_dto(dto)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_item(item_id: UUID, uc: DeleteDriveItem = Depends(get_delete_drive)) -> None:
    await uc.execute(item_id)


@router.post(
    "/uploads",
    response_model=DriveItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload a file to an ObjectStore and create/replace a DriveItem.",
)
async def upload_file(
    space_id: UUID = Form(...),
    name: str = Form(...),
    parent_id: UUID | None = Form(default=None),
    item_id: UUID | None = Form(default=None),
    file: UploadFile = File(...),
    response: Response = None,  # type: ignore[assignment]
    uc: UploadDriveFile = Depends(get_upload_drive),
) -> DriveItemResponse:
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"Upload exceeds the {MAX_UPLOAD_BYTES // (1024 * 1024)} MiB "
                "direct-upload limit. Use the presign endpoint instead."
            ),
        )
    dto = await uc.execute(
        UploadFileCommand(
            space_id=space_id,
            name=name,
            parent_id=parent_id,
            id=item_id,
            data=data,
            mime_type=file.content_type or "application/octet-stream",
        )
    )
    if response is not None:
        attach_etag(response, dto.updated_at)
    return DriveItemResponse.from_dto(dto)


@router.get(
    "/{item_id}/content",
    summary="Stream a DriveItem's bytes (for binary-backed files).",
)
async def download_file(
    item_id: UUID,
    store: ObjectStore = Depends(_get_object_store),
) -> StreamingResponse:
    async with sqlalchemy_uow_factory() as uow:
        item = await uow.drive.get(item_id)
        if item is None:
            raise DriveItemNotFoundError("Drive item was not found.")
        if item.storage_key is None:
            # Text files that never went through the ObjectStore just
            # expose their inline ``content`` through the regular GET.
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item has no binary content; read GET /drive/{id} instead.",
            )
        storage_key = item.storage_key
        mime_type = item.mime_type
        filename = item.name

    stream = await store.stream(storage_key)
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Content-Type": mime_type,
    }
    return StreamingResponse(stream, media_type=mime_type, headers=headers)


class PresignRequest(BaseModel):
    space_id: UUID
    name: str = Field(min_length=1, max_length=200)
    mime_type: str = Field(default="application/octet-stream", max_length=120)
    parent_id: UUID | None = None
    expires_in_seconds: int = Field(default=900, ge=60, le=3600)


class PresignResponse(BaseModel):
    upload_url: str | None
    storage_key: str | None
    expires_in_seconds: int


@router.post(
    "/uploads/presign",
    response_model=PresignResponse,
    summary=(
        "Ask the backend for a direct-upload URL. "
        "Returns null when the configured backend doesn't support presigning "
        "(e.g. the local filesystem) — callers should POST /drive/uploads instead."
    ),
)
async def presign_upload(
    req: PresignRequest,
    store: ObjectStore = Depends(_get_object_store),
) -> PresignResponse:
    from uuid import uuid4

    item_id = uuid4()
    url = await store.presign_upload_url(
        space_id=req.space_id,
        item_id=item_id,
        filename=req.name,
        mime_type=req.mime_type,
        expires_in_seconds=req.expires_in_seconds,
    )
    return PresignResponse(
        upload_url=url,
        storage_key=None if url is None else f"{req.space_id}/{item_id}/{req.name}",
        expires_in_seconds=req.expires_in_seconds,
    )
