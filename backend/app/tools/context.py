from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from app.auth import ActorContext

if TYPE_CHECKING:
    from sqlalchemy.orm import Session


@dataclass
class ToolContext:
    actor: ActorContext
    db: Session | None = None
    idempotency_key: str | None = None
    human_confirmed: bool = False
    agent_run_id: str | None = None
    request_id: str = ""
    trace_id: str = ""
