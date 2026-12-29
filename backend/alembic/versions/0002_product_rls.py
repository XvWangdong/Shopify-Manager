"""Enable row-level security for site-scoped product tables (PostgreSQL only).

Revision ID: 0002_product_rls
Revises: 0001_initial_product
Create Date: 2026-12-28

The application sets a comma-separated site scope per transaction, for example:
    SET LOCAL app.site_scope = 'store-s01,store-s02';
Policies compare store_id against that text array. This matches the current
SQLAlchemy model, where store_id is String(36) (varchar) rather than UUID.
If a deployment switches store_id to UUID, update the policy expressions to
cast the setting to uuid[] instead. SQLite (and other dialects) skip this migration.
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op

from app.config import settings

revision: str = "0002_product_rls"
down_revision: str | None = "0001_initial_product"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

POLICY_NAME = "tenant_isolation"

NOT_NULL_STORE_TABLES = ("site_seo", "content_draft", "listing")
NULLABLE_STORE_TABLES = (
    "timeline_events",
    "media_gen_task",
    "media_gen_draft",
    "asset",
)
SITE_SCOPED_TABLES = NOT_NULL_STORE_TABLES + NULLABLE_STORE_TABLES


def _schema() -> str:
    return settings.db_schema or "public"


def _scope_expr() -> str:
    return "store_id = ANY(string_to_array(current_setting('app.site_scope', true), ','))"


def _nullable_scope_expr() -> str:
    return (
        "store_id IS NULL OR store_id = ANY("
        "string_to_array(current_setting('app.site_scope', true), ','))"
    )


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    schema = _schema()
    for table in SITE_SCOPED_TABLES:
        qualified = f'"{schema}"."{table}"'
        op.execute(f"ALTER TABLE {qualified} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS {POLICY_NAME} ON {qualified}")

        expr = _nullable_scope_expr() if table in NULLABLE_STORE_TABLES else _scope_expr()
        op.execute(
            f"CREATE POLICY {POLICY_NAME} ON {qualified} "
            f"FOR ALL USING ({expr}) WITH CHECK ({expr})"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    schema = _schema()
    for table in SITE_SCOPED_TABLES:
        qualified = f'"{schema}"."{table}"'
        op.execute(f"DROP POLICY IF EXISTS {POLICY_NAME} ON {qualified}")
        op.execute(f"ALTER TABLE {qualified} DISABLE ROW LEVEL SECURITY")
