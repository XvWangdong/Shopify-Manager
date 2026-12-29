"""Seed shared event contracts (idempotent).

Revision ID: 0005_shared_event_contracts_seed
Revises: 0004_shared_rls
Create Date: 2026-12-28
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from sqlalchemy import delete

from app.shared.models import EventContract
from app.shared.seed import SHARED_EVENT_CONTRACTS, seed_shared_event_contracts

revision: str = "0005_shared_event_contracts_seed"
down_revision: str | None = "0004_shared_rls"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    seed_shared_event_contracts(bind)


def downgrade() -> None:
    bind = op.get_bind()
    event_types = [spec["event_type"] for spec in SHARED_EVENT_CONTRACTS]
    table = EventContract.__table__
    bind.execute(
        delete(table).where(table.c.event_type.in_(event_types), table.c.schema_version == 1)
    )
