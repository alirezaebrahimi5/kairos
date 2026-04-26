"""Soft-deleted entities awaiting restore or permanent purge.

A ``TrashedItem`` is a thin envelope around a JSON snapshot of the
original entity. Keeping trash as a single uniform table (rather than
adding ``deleted_at`` to every aggregate) means we only touch the
delete use cases; read paths across every existing bounded context
stay unchanged.

The ``payload`` is shaped after the matching entity's DTO so restore
is a straightforward dict-to-domain rehydration — see
``application/trash/serialize.py``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TrashKind(str, Enum):
    DOC = "doc"
    NOTE = "note"
    EVENT = "event"
    DRIVE = "drive"
    SHEET = "sheet"
    DECK = "deck"


@dataclass
class TrashedItem:
    id: UUID
    space_id: UUID
    kind: TrashKind
    entity_id: UUID
    title: str
    payload: dict[str, Any] = field(default_factory=dict)
    deleted_at: datetime = field(default_factory=_utcnow)
