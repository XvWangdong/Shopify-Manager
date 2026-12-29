from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class ProductFlowState(TypedDict, total=False):
    run_id: str
    conversation_id: str
    actor: dict[str, Any]
    page: str | None
    chips: list[dict[str, Any]]
    goal: str
    params: dict[str, Any]
    refs: dict[str, str]
    task: dict[str, Any] | None
    approval: dict[str, Any] | None
    interrupt: dict[str, Any] | None
    steps: Annotated[list[dict[str, Any]], operator.add]
    result: dict[str, Any] | None
    error: dict[str, Any] | None
