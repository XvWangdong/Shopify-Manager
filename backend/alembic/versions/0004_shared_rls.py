"""Enable row-level security for shared foundation tables (PostgreSQL only).

Revision ID: 0004_shared_rls
Revises: 0003_shared_baseline
Create Date: 2026-12-28

Policies mirror the product RLS migration style (text array app.site_scope).
Worker/production roles with BYPASSRLS are configured outside migrations.
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op

from app.config import settings

revision: str = "0004_shared_rls"
down_revision: str | None = "0003_shared_baseline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

POLICY_NAME = "shared_tenant_isolation"

SCOPED_TABLES = ("store", "file_object", "file_link", "outbox_event", "inbox_event", "audit_log")
NULLABLE_SCOPE_TABLES = ("file_object", "file_link", "audit_log")


def _schema() -> str:
    return settings.shared_db_schema or "shared"


def _scope_expr(table: str) -> str:
    if table == "store":
        return (
            "current_setting('app.site_scope', true) = '*' OR "
            "id = ANY(string_to_array(current_setting('app.site_scope', true), ','))"
        )
    if table in NULLABLE_SCOPE_TABLES:
        return (
            "store_id IS NULL OR "
            "store_id = ANY(string_to_array(current_setting('app.site_scope', true), ','))"
        )
    if table == "outbox_event":
        return "producer = current_setting('app.domain', true)"
    if table == "inbox_event":
        return "consumer_domain = current_setting('app.domain', true)"
    return "true"


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    schema = _schema()
    for table in SCOPED_TABLES:
        qualified = f'"{schema}"."{table}"'
        op.execute(f"ALTER TABLE {qualified} ENABLE ROW LEVEL SECURITY")
        op.execute(f"DROP POLICY IF EXISTS {POLICY_NAME} ON {qualified}")
        expr = _scope_expr(table)
        op.execute(
            f"CREATE POLICY {POLICY_NAME} ON {qualified} "
            f"FOR ALL USING ({expr}) WITH CHECK ({expr})"
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    schema = _schema()
    for table in SCOPED_TABLES:
        qualified = f'"{schema}"."{table}"'
        op.execute(f"DROP POLICY IF EXISTS {POLICY_NAME} ON {qualified}")
        op.execute(f"ALTER TABLE {qualified} DISABLE ROW LEVEL SECURITY")
