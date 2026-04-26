"""Auth endpoints — register, login, logout, /me."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, EmailStr, Field

from app.application.auth.dto import IssuedSessionDTO, UserDTO
from app.application.auth.use_cases import (
    LoginUser,
    LoginUserCommand,
    LogoutUser,
    RegisterUser,
    RegisterUserCommand,
)
from app.config import Settings, get_settings
from app.domain.auth.errors import RegistrationDisabledError
from app.infrastructure.unit_of_work import sqlalchemy_uow_factory
from app.interfaces.api.security import AuthContext, optional_user


router = APIRouter(prefix="/auth", tags=["auth"])


class UserResponse(BaseModel):
    id: UUID
    email: str
    name: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_dto(cls, dto: UserDTO) -> "UserResponse":
        return cls(**dto.__dict__)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    name: str = Field(default="", max_length=120)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class MeResponse(BaseModel):
    user: UserResponse | None
    auth_enabled: bool
    is_local_fallback: bool
    allow_registration: bool


def _set_session_cookie(response: Response, issued: IssuedSessionDTO, settings: Settings) -> None:
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=issued.token,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite=settings.auth_cookie_samesite,
        domain=settings.auth_cookie_domain,
        expires=issued.expires_at,
        path="/",
    )


def _get_register() -> RegisterUser:
    return RegisterUser(sqlalchemy_uow_factory)


def _get_login() -> LoginUser:
    return LoginUser(sqlalchemy_uow_factory)


def _get_logout() -> LogoutUser:
    return LogoutUser(sqlalchemy_uow_factory)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    response: Response,
    settings: Settings = Depends(get_settings),
    uc: RegisterUser = Depends(_get_register),
) -> UserResponse:
    # Registration gate. When ``allow_registration`` is False the API
    # refuses to create new accounts — the install is expected to have
    # its users bootstrapped from env vars (see ``KAIROS_ADMIN_EMAIL``)
    # or created out-of-band.
    if settings.auth_enabled and not settings.allow_registration:
        raise RegistrationDisabledError(
            "Public registration is disabled on this server.",
        )
    issued = await uc.execute(
        RegisterUserCommand(email=body.email, password=body.password, name=body.name)
    )
    _set_session_cookie(response, issued, settings)
    return UserResponse.from_dto(issued.user)


@router.post("/login", response_model=UserResponse)
async def login(
    body: LoginRequest,
    response: Response,
    settings: Settings = Depends(get_settings),
    uc: LoginUser = Depends(_get_login),
) -> UserResponse:
    issued = await uc.execute(LoginUserCommand(email=body.email, password=body.password))
    _set_session_cookie(response, issued, settings)
    return UserResponse.from_dto(issued.user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    settings: Settings = Depends(get_settings),
    uc: LogoutUser = Depends(_get_logout),
) -> Response:
    token = request.cookies.get(settings.auth_cookie_name) or ""
    if token:
        await uc.execute(token)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(
        settings.auth_cookie_name,
        domain=settings.auth_cookie_domain,
        path="/",
    )
    return response


# Separate router: `/me` lives outside `/auth`.
me_router = APIRouter(tags=["auth"])


@me_router.get("/me", response_model=MeResponse)
async def me(
    ctx: AuthContext | None = Depends(optional_user),
    settings: Settings = Depends(get_settings),
) -> MeResponse:
    return MeResponse(
        user=UserResponse.from_dto(ctx.user) if ctx is not None else None,
        auth_enabled=settings.auth_enabled,
        is_local_fallback=bool(ctx and ctx.is_local_fallback),
        allow_registration=settings.allow_registration,
    )
