"""Auth use cases.

All the side effects involving password hashing and token minting live
here so the domain entities stay pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from app.application.auth.dto import IssuedSessionDTO, UserDTO
from app.application.auth.passwords import (
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)
from app.application.shared.unit_of_work import UnitOfWorkFactory
from app.domain.auth.entities import DEFAULT_SESSION_TTL, Session, User, normalize_email
from app.domain.auth.errors import (
    EmailAlreadyRegisteredError,
    InvalidCredentialsError,
    SessionExpiredError,
    UserNotFoundError,
)
from app.domain.shared.ids import new_id, resolve_id


@dataclass(frozen=True)
class RegisterUserCommand:
    email: str
    password: str
    name: str = ""
    id: UUID | None = None


@dataclass(frozen=True)
class LoginUserCommand:
    email: str
    password: str


class RegisterUser:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: RegisterUserCommand) -> IssuedSessionDTO:
        email = normalize_email(command.email)
        password_hash = hash_password(command.password)
        async with self._uow_factory() as uow:
            if await uow.users.get_by_email(email) is not None:
                raise EmailAlreadyRegisteredError(
                    "That email already has a Kairos account.",
                )
            user = User.create(
                id=resolve_id(command.id),
                email=email,
                password_hash=password_hash,
                name=command.name,
            )
            await uow.users.add(user)

            token = generate_session_token()
            session = Session.create(
                id=new_id(),
                user_id=user.id,
                token_hash=hash_session_token(token),
            )
            await uow.sessions.add(session)
            await uow.commit()

            return IssuedSessionDTO(
                user=UserDTO.from_entity(user),
                token=token,
                expires_at=session.expires_at,
            )


class LoginUser:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, command: LoginUserCommand) -> IssuedSessionDTO:
        email = normalize_email(command.email)
        async with self._uow_factory() as uow:
            user = await uow.users.get_by_email(email)
            if user is None or not verify_password(command.password, user.password_hash):
                raise InvalidCredentialsError("Email or password is incorrect.")

            token = generate_session_token()
            session = Session.create(
                id=new_id(),
                user_id=user.id,
                token_hash=hash_session_token(token),
            )
            await uow.sessions.add(session)
            await uow.commit()

            return IssuedSessionDTO(
                user=UserDTO.from_entity(user),
                token=token,
                expires_at=session.expires_at,
            )


class LogoutUser:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, token: str) -> None:
        if not token:
            return
        async with self._uow_factory() as uow:
            session = await uow.sessions.get_by_token_hash(hash_session_token(token))
            if session is not None:
                await uow.sessions.delete(session.id)
                await uow.commit()


class ResolveSession:
    """Used by the ``require_user`` FastAPI dependency on every request.

    Also transparently bumps ``last_seen_at`` so idle sessions stay fresh
    without the caller caring. Returns ``None`` when the token is unknown
    or expired so the dependency layer can decide how to respond (401,
    redirect to /login, …).
    """

    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        *,
        ttl: timedelta = DEFAULT_SESSION_TTL,
    ) -> None:
        self._uow_factory = uow_factory
        self._ttl = ttl

    async def execute(self, token: str) -> UserDTO | None:
        if not token:
            return None
        token_hash = hash_session_token(token)
        async with self._uow_factory() as uow:
            session = await uow.sessions.get_by_token_hash(token_hash)
            if session is None:
                return None
            if session.is_expired():
                await uow.sessions.delete(session.id)
                await uow.commit()
                raise SessionExpiredError("Session has expired. Please sign in again.")

            user = await uow.users.get(session.user_id)
            if user is None:
                # Orphaned session — surface as not-authenticated but clean up.
                await uow.sessions.delete(session.id)
                await uow.commit()
                return None

            session.touch()
            await uow.sessions.touch(session)
            await uow.commit()
            return UserDTO.from_entity(user)


class GetUser:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    async def execute(self, user_id: UUID) -> UserDTO:
        async with self._uow_factory() as uow:
            user = await uow.users.get(user_id)
            if user is None:
                raise UserNotFoundError("User was not found.")
            return UserDTO.from_entity(user)
