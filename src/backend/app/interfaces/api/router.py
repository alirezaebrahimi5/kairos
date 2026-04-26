from __future__ import annotations

from fastapi import APIRouter

from app.interfaces.api.v1 import v1_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(v1_router)


@api_router.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}


@api_router.get("/ready", tags=["health"])
async def ready() -> dict[str, str]:
    return {"status": "ready"}
