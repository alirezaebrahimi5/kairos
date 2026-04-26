"""Auth DTOs — flat dataclasses returned from the application layer."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.domain.auth.entities import User


@dataclass(frozen=True)
class UserDTO:
    id: UUID
    email: str
    name: str
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, user: User) -> "UserDTO":
        return cls(
            id=user.id,
            email=user.email,
            name=user.name,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )


@dataclass(frozen=True)
class IssuedSessionDTO:
    """The one shape that carries the raw session token.

    Returned by ``LoginUser`` / ``RegisterUser`` so the interface layer
    can drop ``token`` into an ``HttpOnly`` cookie and discard it.
    The token never appears anywhere else — not in logs, not in the DB.
    """

    user: UserDTO
    token: str
    expires_at: datetime
