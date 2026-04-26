from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.auth.ports import SessionRepository, UserRepository
from app.domain.auth.entities import Session, User, normalize_email
from app.infrastructure.db.models import AuthSessionRow, UserRow


def _as_utc(value: datetime) -> datetime:
    """Coerce to timezone-aware UTC.

    SQLite's DATETIME affinity stores naive strings, so SQLAlchemy hands
    us naive datetimes on the way back out even though we always write
    aware UTC values.  Normalising here keeps the domain layer's "everything
    is aware" contract intact without spreading tz-juggling across every
    ``is_expired``-style call-site.
    """

    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class SqlAlchemyUserRepository(UserRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: UserRow) -> User:
        return User(
            id=row.id,
            email=row.email,
            password_hash=row.password_hash,
            name=row.name,
            created_at=_as_utc(row.created_at),
            updated_at=_as_utc(row.updated_at),
        )

    async def add(self, user: User) -> None:
        self._session.add(
            UserRow(
                id=user.id,
                email=user.email,
                password_hash=user.password_hash,
                name=user.name,
                created_at=user.created_at,
                updated_at=user.updated_at,
            )
        )

    async def get(self, user_id: UUID) -> User | None:
        row = await self._session.get(UserRow, user_id)
        return self._to_domain(row) if row is not None else None

    async def get_by_email(self, email: str) -> User | None:
        try:
            normalized = normalize_email(email)
        except Exception:
            return None
        row = (
            await self._session.scalars(
                select(UserRow).where(UserRow.email == normalized)
            )
        ).first()
        return self._to_domain(row) if row is not None else None

    async def update(self, user: User) -> None:
        row = await self._session.get(UserRow, user.id)
        if row is None:
            return
        row.email = user.email
        row.password_hash = user.password_hash
        row.name = user.name
        row.updated_at = user.updated_at


class SqlAlchemySessionRepository(SessionRepository):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _to_domain(row: AuthSessionRow) -> Session:
        return Session(
            id=row.id,
            user_id=row.user_id,
            token_hash=row.token_hash,
            expires_at=_as_utc(row.expires_at),
            created_at=_as_utc(row.created_at),
            last_seen_at=_as_utc(row.last_seen_at),
        )

    async def add(self, session: Session) -> None:
        self._session.add(
            AuthSessionRow(
                id=session.id,
                user_id=session.user_id,
                token_hash=session.token_hash,
                expires_at=session.expires_at,
                created_at=session.created_at,
                last_seen_at=session.last_seen_at,
            )
        )

    async def get_by_token_hash(self, token_hash: str) -> Session | None:
        row = (
            await self._session.scalars(
                select(AuthSessionRow).where(AuthSessionRow.token_hash == token_hash)
            )
        ).first()
        return self._to_domain(row) if row is not None else None

    async def touch(self, session: Session) -> None:
        row = await self._session.get(AuthSessionRow, session.id)
        if row is None:
            return
        row.last_seen_at = session.last_seen_at

    async def delete(self, session_id: UUID) -> None:
        row = await self._session.get(AuthSessionRow, session_id)
        if row is not None:
            await self._session.delete(row)

    async def delete_expired(self) -> int:
        now = datetime.now(timezone.utc)
        result = await self._session.execute(
            delete(AuthSessionRow).where(AuthSessionRow.expires_at <= now)
        )
        return int(result.rowcount or 0)
