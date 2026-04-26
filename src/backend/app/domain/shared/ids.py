"""ID helpers shared by every bounded context."""

from __future__ import annotations

from uuid import UUID, uuid4


def new_id() -> UUID:
    """Generate a random v4 UUID used as the primary key of new entities."""
    return uuid4()


def parse_id(raw: str | UUID) -> UUID:
    """Accept either a ``UUID`` instance or its string representation.

    Raises ``ValueError`` if the string is not a valid UUID.
    """
    if isinstance(raw, UUID):
        return raw
    return UUID(str(raw))


def resolve_id(override: UUID | str | None) -> UUID:
    """Use the client-provided id when given, otherwise mint a new UUID.

    Lets callers (REST/MCP/test code) opt into idempotent creates by sending
    a UUID they generated themselves. Used to support optimistic UI on the
    frontend: the client produces the id, writes it into the local cache,
    then posts the entity — no round-trip needed to learn the server id.
    """
    if override is None:
        return new_id()
    return parse_id(override)
