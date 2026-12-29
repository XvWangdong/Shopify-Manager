"""Shared foundation baseline schema (tables + seed data).

Revision ID: 0003_shared_baseline
Revises: 0002_product_rls
Create Date: 2026-12-28

Creates the shared SQLAlchemy metadata tables (schema configurable via
SHARED_DB_SCHEMA; defaults to "shared" on PostgreSQL and no schema on SQLite)
and seeds system dictionaries and code sequence definitions.
"""
from __future__ import annotations

import re
from collections.abc import Sequence

from alembic import op
from sqlalchemy import text

from app.config import settings
from app.shared.models import SharedBase
from app.shared.seed import seed_shared_defaults

revision: str = "0003_shared_baseline"
down_revision: str | None = "0002_product_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SCHEMA_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _shared_schema() -> str | None:
    return SharedBase.metadata.schema


def upgrade() -> None:
    bind = op.get_bind()
    schema = _shared_schema()
    if bind.dialect.name == "postgresql":
        target = schema or settings.shared_db_schema or "shared"
        if not _SCHEMA_RE.match(target):
            raise ValueError(f"Invalid shared schema name: {target!r}")
        op.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{target}"'))
    SharedBase.metadata.create_all(bind=bind)
    seed_shared_defaults(bind)


def downgrade() -> None:
    bind = op.get_bind()
    SharedBase.metadata.drop_all(bind=bind)
