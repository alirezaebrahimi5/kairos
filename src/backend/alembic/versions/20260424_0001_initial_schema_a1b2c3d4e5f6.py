"""initial schema — mirror of ``Base.metadata`` as of v0.2.

Revision ID: a1b2c3d4e5f6
Revises:
Create Date: 2026-04-24 00:00:00

Strategy note
-------------
The initial revision calls ``Base.metadata.create_all()`` rather than
enumerating every column in raw ``op.create_table(...)`` calls. That is
deliberate: prior to Alembic's introduction, Kairos built its schema
from ``Base.metadata`` on boot, so using the same source of truth here
guarantees a freshly-migrated database is byte-identical to one created
the old way — which is important for the stamp-then-upgrade path that
``app.infrastructure.db.startup`` takes for pre-existing installs.

Future revisions will use the conventional ``op.create_table`` / ``op.add_column``
idiom so the diff history stays readable.
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import text

from alembic import op
from app.infrastructure.db import models  # noqa: F401 — registers tables on Base.metadata
from app.infrastructure.db.base import Base

revision: str = "a1b2c3d4e5f6"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    # FTS5 virtual table — optional but ubiquitous in the runtime path.
    if bind.dialect.name == "sqlite":
        try:
            bind.execute(
                text(
                    "CREATE VIRTUAL TABLE IF NOT EXISTS search_index USING fts5("
                    "kind UNINDEXED, entity_id UNINDEXED, space_id UNINDEXED, "
                    "title, body, tags, "
                    "tokenize = 'porter unicode61 remove_diacritics 2'"
                    ")"
                )
            )
        except Exception:
            # SQLite builds without FTS5 fall back to LIKE scan at runtime.
            pass


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        bind.execute(text("DROP TABLE IF EXISTS search_index"))
    Base.metadata.drop_all(bind=bind)
