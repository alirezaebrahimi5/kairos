"""API routes for {title} — scaffolded. Add use cases under ``app/application/`` and call them here."""

from typing import Any

from fastapi import APIRouter

router = APIRouter(prefix="/{url_segment}", tags=["{tag}"])


@router.get("/", summary="{title} — root (replace with real endpoints)")
async def {handler}_root() -> dict[str, Any]:
    return {{"ok": True, "scaffold": "{url_segment}", "message": "Replace with real handlers."}}
