from __future__ import annotations

from typing import Any

from app.auth import ActorContext

PAGE_TO_SUBGRAPH: dict[str, str] = {
    "/product-discovery": "discovery",
    "/product-candidates": "discovery",
    "/product-candidate-detail": "discovery",
    "/product-due-diligence": "due_diligence",
    "/product-dd-records": "due_diligence",
    "/product-dd-detail": "due_diligence",
    "/product-content": "content_draft",
    "/product-media-gen": "asset_generation",
    "/product-listing": "listing_publish",
}

INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "discovery": ("抓取", "采集", "选品", "找爆品", "导入候选", "crawl"),
    "due_diligence": ("尽调", "测算", "毛利", "售价", "roas", "风险", "能不能上架", "due diligence"),
    "content_draft": ("详情页", "文案", "seo", "内容草稿", "content"),
    "asset_generation": ("素材", "图片", "场景图", "comfyui", "media"),
    "listing_publish": ("上架", "发布", "下架", "listing", "多店铺"),
}


def _result(
    *,
    mode: str,
    subgraph: str | None,
    reason: str,
    fallback: bool,
) -> dict[str, Any]:
    return {
        "mode": mode,
        "routed_agent": "product",
        "agent_name": "Product Agent",
        "subgraph": subgraph,
        "reason": reason,
        "fallback": fallback,
    }


def _match_keyword(message: str) -> tuple[str | None, str | None]:
    lowered = (message or "").strip().lower()
    if not lowered:
        return None, None
    for subgraph, keywords in INTENT_KEYWORDS.items():
        for keyword in keywords:
            if keyword.lower() in lowered:
                return subgraph, keyword
    return None, None


def route_request(
    actor: ActorContext,
    *,
    page: str | None = None,
    message: str = "",
    mode: str = "auto",
    target_agent: str | None = None,
) -> dict[str, Any]:
    fallback = False
    fallback_reason = ""

    if mode == "direct":
        if target_agent in (None, "product") and page in PAGE_TO_SUBGRAPH:
            actor.require("agent:use")
            return _result(
                mode="direct",
                subgraph=PAGE_TO_SUBGRAPH[page],
                reason=f"direct page {page} -> {PAGE_TO_SUBGRAPH[page]}",
                fallback=False,
            )
        fallback = True
        if target_agent not in (None, "product"):
            fallback_reason = f"target_agent={target_agent} 不支持 direct"
        elif page not in PAGE_TO_SUBGRAPH:
            fallback_reason = f"page={page} 未映射到 Product 子图"
        else:
            fallback_reason = "direct 校验失败"

    actor.require("agent:use")

    subgraph, matched_keyword = _match_keyword(message)
    if subgraph is not None:
        reason = f"intent keyword matched: {matched_keyword}"
        if fallback:
            reason = f"{fallback_reason}; {reason}"
        return _result(mode="auto", subgraph=subgraph, reason=reason, fallback=fallback)

    if page in PAGE_TO_SUBGRAPH and not (message or "").strip():
        reason = f"page default {page} -> {PAGE_TO_SUBGRAPH[page]}"
        if fallback:
            reason = f"{fallback_reason}; {reason}"
        return _result(
            mode="auto",
            subgraph=PAGE_TO_SUBGRAPH[page],
            reason=reason,
            fallback=fallback,
        )

    reason = "clarify: 无法确定子图"
    if fallback:
        reason = f"{fallback_reason}; {reason}"
    return _result(mode="auto", subgraph=None, reason=reason, fallback=fallback)
