"""Anytype-style *objects* — custom types + relations.

This is the **v1** of a feature that could grow indefinitely. What we
ship here is the minimum load-bearing structure:

* ``ObjectType`` — a user-defined "class" with an emoji, name and a
  list of ``FieldDef`` schemas.
* ``FieldDef`` — a single typed property on a type (``text``, ``number``,
  ``date``, ``select``, ``relation``).
* ``ObjectRecord`` — an instance of an ``ObjectType`` with a JSON blob
  of property values keyed by field name.

What this deliberately *doesn't* include (yet):

* A query language à la Anytype's "sets". Listing uses simple
  ``(type_id, updated_at DESC)``.
* Multiple views per type (table / board / calendar / gallery). The
  frontend renders a single generic table.
* Field-level change tracking. Whole-record updates replace
  ``properties``.

The data model is deliberately shaped so those can be layered on later
without a migration.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any
from uuid import UUID

from app.domain.shared.errors import ValidationError


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class FieldKind(str, Enum):
    TEXT = "text"
    NUMBER = "number"
    DATE = "date"
    SELECT = "select"
    CHECKBOX = "checkbox"
    RELATION = "relation"


@dataclass(frozen=True)
class FieldDef:
    name: str
    kind: FieldKind
    label: str = ""
    options: tuple[str, ...] = ()  # for SELECT
    relation_type_id: UUID | None = None  # for RELATION
    required: bool = False

    def validate_value(self, value: Any) -> Any:  # noqa: ANN401 — JSON comes in unknown
        if value is None:
            if self.required:
                raise ValidationError(f"Field {self.name!r} is required.")
            return None
        if self.kind is FieldKind.TEXT:
            return str(value)
        if self.kind is FieldKind.NUMBER:
            try:
                return float(value)
            except (TypeError, ValueError) as err:
                raise ValidationError(f"Field {self.name!r} must be numeric.") from err
        if self.kind is FieldKind.DATE:
            if isinstance(value, datetime):
                return value.isoformat()
            return str(value)  # trust caller's ISO string
        if self.kind is FieldKind.SELECT:
            v = str(value)
            if self.options and v not in self.options:
                raise ValidationError(
                    f"Field {self.name!r} must be one of {list(self.options)}."
                )
            return v
        if self.kind is FieldKind.CHECKBOX:
            return bool(value)
        if self.kind is FieldKind.RELATION:
            # Relations are stored as UUID strings; we don't eagerly
            # check that the target exists to keep this pure.
            return str(value)
        return value


@dataclass
class ObjectType:
    id: UUID
    space_id: UUID
    name: str
    emoji: str = "🧩"
    fields: list[FieldDef] = field(default_factory=list)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def rename(self, name: str) -> None:
        if not name.strip():
            raise ValidationError("Object type name cannot be empty.")
        self.name = name.strip()[:120]
        self.updated_at = _utcnow()

    def set_fields(self, fields: list[FieldDef]) -> None:
        # Enforce unique field names (they double as property keys).
        seen: set[str] = set()
        for f in fields:
            if f.name in seen:
                raise ValidationError(f"Duplicate field name: {f.name!r}.")
            seen.add(f.name)
        self.fields = list(fields)
        self.updated_at = _utcnow()


@dataclass
class ObjectRecord:
    id: UUID
    space_id: UUID
    type_id: UUID
    title: str
    properties: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)

    def update(
        self,
        *,
        title: str | None = None,
        properties: dict[str, Any] | None = None,
        schema: list[FieldDef] | None = None,
    ) -> None:
        if title is not None:
            cleaned = title.strip()
            if not cleaned:
                raise ValidationError("Object title cannot be empty.")
            self.title = cleaned[:200]
        if properties is not None:
            if schema is not None:
                validated: dict[str, Any] = {}
                by_name = {f.name: f for f in schema}
                for key, val in properties.items():
                    if key in by_name:
                        validated[key] = by_name[key].validate_value(val)
                    else:
                        # Unknown field — keep as-is so schema migrations
                        # don't drop user data silently.
                        validated[key] = val
                self.properties = validated
            else:
                self.properties = dict(properties)
        self.updated_at = _utcnow()
