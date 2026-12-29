from __future__ import annotations

from typing import Any

from app.agent.agent_card import DEFAULT_PAGES
from app.agent.router import PAGE_TO_SUBGRAPH, route_request
from app.auth import ActorContext

VALID_SUBGRAPHS: frozenset[str] = frozenset(
    {"discovery", "due_diligence", "content_draft", "asset_generation", "listing_publish"}
)

_ALLOWED_SUBGRAPHS_BY_PAGE: dict[str, frozenset[str]] = {
    page: frozenset({subgraph}) for page, subgraph in PAGE_TO_SUBGRAPH.items()
}
_ALLOWED_SUBGRAPHS_BY_PAGE["/product-candidates"] = frozenset({"discovery", "due_diligence"})
_ALLOWED_SUBGRAPHS_BY_PAGE["/product-candidate-detail"] = frozenset({"discovery", "due_diligence"})


def validate_context_page(page: str | None) -> bool:
    return isinstance(page, str) and page in DEFAULT_PAGES


def validate_route(page: str | None, subgraph: str | None) -> bool:
    if not isinstance(page, str) or not isinstance(subgraph, str):
        return False
    allowed = _ALLOWED_SUBGRAPHS_BY_PAGE.get(page)
    if allowed is None:
        return False
    return subgraph in allowed


def route_for(
    actor: ActorContext,
    page: str | None,
    message: str = "",
    mode: str = "auto",
    target_agent: str | None = None,
) -> dict[str, Any]:
    return route_request(
        actor,
        page=page,
        message=message,
        mode=mode,
        target_agent=target_agent,
    )
