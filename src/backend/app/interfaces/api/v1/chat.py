from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.application.chat.use_cases import Chat
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory

router = APIRouter(prefix="/chat", tags=["chat"])


def get_chat_use_case() -> Chat:
    return Chat(sqlalchemy_uow_factory)


class ChatRequest(BaseModel):
    space_id: UUID
    message: str = Field(min_length=1, max_length=2000)


class ChatAction(BaseModel):
    tool: str
    args: dict[str, Any]
    result: dict[str, Any] | None = None


class ChatResponse(BaseModel):
    reply: str
    intent: str
    actions: list[ChatAction]


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    uc: Chat = Depends(get_chat_use_case),
) -> ChatResponse:
    turn = await uc.execute(space_id=request.space_id, message=request.message)
    return ChatResponse(
        reply=turn.reply,
        intent=turn.intent,
        actions=[ChatAction(tool=a.tool, args=a.args, result=a.result) for a in turn.actions],
    )
