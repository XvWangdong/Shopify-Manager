from __future__ import annotations

from dataclasses import dataclass, field

from app.tools.registry import list_auto_tools, list_human_gated_tools
from app.tools.specs import PRODUCT_TOOL_SPECS

DEFAULT_PAGES: tuple[str, ...] = (
    "/product-discovery",
    "/product-candidates",
    "/product-candidate-detail",
    "/product-due-diligence",
    "/product-dd-records",
    "/product-dd-detail",
    "/product-products",
    "/product-manual-upload",
    "/product-detail",
    "/product-content",
    "/product-media-gen",
    "/product-listing",
)

SUBGRAPHS: dict[str, tuple[str, str]] = {
    "discovery": ("product_discovery", "1.0.0"),
    "due_diligence": ("product_due_diligence", "1.0.0"),
    "content_draft": ("product_content_draft", "1.0.0"),
    "asset_generation": ("product_asset_generation", "1.0.0"),
    "listing_publish": ("product_listing_publish", "1.0.0"),
}

PROMPT_KEYS: dict[str, str] = {
    "router": "product.agent.router@1.0.0",
    "dd_suggestion": "product.dd.suggestion@1.2.0",
    "content_draft": "product.content.draft@1.1.0",
    "media_suggest": "product.media.params_suggest@1.0.0",
    "discovery_summary": "product.discovery.summary@1.0.0",
    "listing_summary": "product.listing.summary@1.0.0",
}


@dataclass(frozen=True)
class ProductAgentCard:
    name: str = "product"
    display_name: str = "Product Agent"
    domain: str = "product"
    version: str = "1.0.0"
    owner: str = "product-team"
    default_pages: tuple[str, ...] = field(default_factory=lambda: DEFAULT_PAGES)
    subgraphs: dict[str, tuple[str, str]] = field(default_factory=lambda: dict(SUBGRAPHS))
    prompt_keys: dict[str, str] = field(default_factory=lambda: dict(PROMPT_KEYS))

    @property
    def tools(self) -> tuple[str, ...]:
        return tuple(PRODUCT_TOOL_SPECS.keys())

    @property
    def auto_tools(self) -> tuple[str, ...]:
        return tuple(list_auto_tools())

    @property
    def human_gated_tools(self) -> tuple[str, ...]:
        return tuple(list_human_gated_tools())


product_agent_card = ProductAgentCard()
