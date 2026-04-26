from __future__ import annotations

from fastapi import APIRouter, Depends

from app.interfaces.api.security import require_user
from app.interfaces.api.v1.auth import me_router as me_router
from app.interfaces.api.v1.auth import router as auth_router
from app.interfaces.api.v1.backup import router as backup_router
from app.interfaces.api.v1.calendar import router as calendar_router
from app.interfaces.api.v1.chat import router as chat_router
from app.interfaces.api.v1.docs import router as docs_router
from app.interfaces.api.v1.drive import router as drive_router
from app.interfaces.api.v1.mail import router as mail_router
from app.interfaces.api.v1.accounts import router as accounts_router
from app.interfaces.api.v1.notes import router as notes_router
from app.interfaces.api.v1.objects import router as objects_router
from app.interfaces.api.v1.search import router as search_router
from app.interfaces.api.v1.sheets import router as sheets_router
from app.interfaces.api.v1.slides import router as slides_router
from app.interfaces.api.v1.spaces import router as spaces_router
from app.interfaces.api.v1.trash import router as trash_router

v1_router = APIRouter()

# Public — don't gate on ``require_user``.
v1_router.include_router(auth_router)
v1_router.include_router(me_router)

# Spaces already use the AuthContext in-handler (for ownership scoping).
v1_router.include_router(spaces_router)

# Everything else: a single ``require_user`` dependency injected at the
# include layer keeps handler signatures untouched while still rejecting
# anonymous callers when ``AUTH_ENABLED=true`` is set.
_authed = [Depends(require_user)]
v1_router.include_router(docs_router, dependencies=_authed)
v1_router.include_router(notes_router, dependencies=_authed)
v1_router.include_router(calendar_router, dependencies=_authed)
v1_router.include_router(drive_router, dependencies=_authed)
v1_router.include_router(mail_router, dependencies=_authed)
v1_router.include_router(sheets_router, dependencies=_authed)
v1_router.include_router(slides_router, dependencies=_authed)
v1_router.include_router(search_router, dependencies=_authed)
v1_router.include_router(chat_router, dependencies=_authed)
v1_router.include_router(trash_router, dependencies=_authed)
v1_router.include_router(objects_router, dependencies=_authed)
v1_router.include_router(accounts_router, dependencies=_authed)
v1_router.include_router(backup_router, dependencies=_authed)
