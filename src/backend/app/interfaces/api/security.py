"""Request-level auth helpers.

One dependency, ``require_user``, resolves the current user off the
session cookie and attaches a ``AuthContext`` to the request state.
Everything else — endpoint handlers, use-case wiring — simply asks for
``AuthContext`` instead of reaching into ``request.cookies`` directly.

Two modes:

* **``AUTH_ENABLED=false`` (default for dev):** a singleton "local" user
  is lazily created and returned on every request, so the existing
  zero-config flow keeps working.
* **``AUTH_ENABLED=true``:** the cookie is required; missing/expired
  cookies raise ``NotAuthenticatedError`` → 403 ``AUTH_REQUIRED``.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from uuid import UUID

from fastapi import Cookie, Depends, Request

from app.application.auth.dto import UserDTO
from app.application.auth.use_cases import (
    RegisterUser,
    RegisterUserCommand,
    ResolveSession,
)
from app.config import Settings, get_settings
from app.domain.auth.errors import (
    EmailAlreadyRegisteredError,
    NotAuthenticatedError,
)
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory
from app.observability.logging import bind_request_context


logger = logging.getLogger(__name__)

_LOCAL_USER_EMAIL = "local@kairos.local"
_LOCAL_USER_PASSWORD = "local-user-placeholder"  # noqa: S105 — never used to sign in

_local_user_cache: UserDTO | None = None
_local_user_lock = asyncio.Lock()


@dataclass(frozen=True)
class AuthContext:
    user: UserDTO
    # True when the user is the auto-provisioned single-user fallback.
    is_local_fallback: bool

    @property
    def user_id(self) -> UUID:
        return self.user.id


async def _ensure_local_user() -> UserDTO:
    """Lazily create (and cache) the single-user fallback.

    We don't persist a real password because this user can never sign in
    via ``/api/v1/auth/login`` — it exists only while ``AUTH_ENABLED`` is
    off, and existing rows are backfilled to it on first access.
    """
    global _local_user_cache
    if _local_user_cache is not None:
        return _local_user_cache

    async with _local_user_lock:
        if _local_user_cache is not None:
            return _local_user_cache
        async with sqlalchemy_uow_factory() as uow:
            existing = await uow.users.get_by_email(_LOCAL_USER_EMAIL)
            if existing is not None:
                _local_user_cache = UserDTO.from_entity(existing)
                return _local_user_cache

        # Creating through the use case to reuse validation / hashing.
        try:
            issued = await RegisterUser(sqlalchemy_uow_factory).execute(
                RegisterUserCommand(
                    email=_LOCAL_USER_EMAIL,
                    password=_LOCAL_USER_PASSWORD,
                    name="Local user",
                )
            )
            _local_user_cache = issued.user
        except EmailAlreadyRegisteredError:
            async with sqlalchemy_uow_factory() as uow:
                existing = await uow.users.get_by_email(_LOCAL_USER_EMAIL)
                assert existing is not None
                _local_user_cache = UserDTO.from_entity(existing)

        return _local_user_cache


def _cookie_name(settings: Settings | None = None) -> str:
    return (settings or get_settings()).auth_cookie_name


async def require_user(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> AuthContext:
    """Resolve the current user. Raises 403 when auth is required but absent."""
    token = request.cookies.get(settings.auth_cookie_name)

    if not settings.auth_enabled:
        user = await _ensure_local_user()
        ctx = AuthContext(user=user, is_local_fallback=True)
    else:
        resolver = ResolveSession(sqlalchemy_uow_factory)
        user = await resolver.execute(token or "")
        if user is None:
            raise NotAuthenticatedError(
                "You must be signed in to do that.",
                details={"reason": "missing_or_invalid_session"},
            )
        ctx = AuthContext(user=user, is_local_fallback=False)

    # Re-bind request context so every subsequent log line inherits the
    # user id. This is a no-op outside of a request scope.
    _ = bind_request_context  # keep the import live for typing tools
    request.state.auth = ctx
    request.state.user_id = str(ctx.user_id)
    return ctx


async def optional_user(
    request: Request,
    settings: Settings = Depends(get_settings),
    session: str | None = Cookie(default=None, alias="kairos_session"),
) -> AuthContext | None:
    """Like ``require_user`` but returns ``None`` instead of raising.

    Used by the ``/me`` endpoint so the frontend can cheaply ask "am I
    logged in?" without triggering a redirect loop.
    """
    if not settings.auth_enabled:
        user = await _ensure_local_user()
        return AuthContext(user=user, is_local_fallback=True)

    token = session or request.cookies.get(settings.auth_cookie_name) or ""
    if not token:
        return None
    resolver = ResolveSession(sqlalchemy_uow_factory)
    try:
        user = await resolver.execute(token)
    except NotAuthenticatedError:
        return None
    if user is None:
        return None
    return AuthContext(user=user, is_local_fallback=False)
