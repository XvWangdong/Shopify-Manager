"""Widen product varchar columns that previously truncated valid values on PostgreSQL.

Revision ID: 0006_widen_product_varchar_columns
Revises: 0005_shared_event_contracts_seed
Create Date: 2026-12-29

SQLite does not enforce varchar lengths, so these mismatches were only visible
on PostgreSQL:
- crawl_template.dedupe_scope / crawl_task.dedupe_scope: "candidate_pool_and_batch" (24 > 16)
- listing.status / previous_status and listing_publish_record.status:
  "awaiting_approval" (17 > 16)
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

from app.config import settings

revision: str = "0006_widen_product_varchar_columns"
down_revision: str | None = "0005_shared_event_contracts_seed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMN_CHANGES = (
    ("crawl_template", "dedupe_scope", 32, 16, False),
    ("crawl_task", "dedupe_scope", 32, 16, False),
    ("listing", "status", 24, 16, False),
    ("listing", "previous_status", 24, 16, True),
    ("listing_publish_record", "status", 24, 16, False),
)


def _schema() -> str | None:
    return settings.db_schema or None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    schema = _schema()
    for table, column, new_len, old_len, nullable in COLUMN_CHANGES:
        op.alter_column(
            table,
            column,
            type_=sa.String(new_len),
            existing_type=sa.String(old_len),
            existing_nullable=nullable,
            schema=schema,
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    schema = _schema()
    for table, column, new_len, old_len, nullable in COLUMN_CHANGES:
        op.alter_column(
            table,
            column,
            type_=sa.String(old_len),
            existing_type=sa.String(new_len),
            existing_nullable=nullable,
            schema=schema,
        )
