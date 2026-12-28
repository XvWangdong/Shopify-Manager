from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.services.calc import calculate_dd


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def suggest_due_diligence(candidate: Any, dd: Any) -> dict[str, Any]:
    inputs = {
        "product_cost": dd.product_cost,
        "logistics_cost": dd.logistics_cost,
        "sale_price": dd.sale_price,
        "target_roas": dd.target_roas,
        "platform_fee_pct": dd.platform_fee_pct,
        "refund_rate_pct": dd.refund_rate_pct,
    }
    derived = calculate_dd(inputs)
    suggested_price = dd.sale_price or candidate.price_amount or None
    if suggested_price is None and dd.product_cost is not None:
        suggested_price = (dd.product_cost + (dd.logistics_cost or 0)) * 3

    if dd.product_cost is None or dd.sale_price is None or dd.target_roas is None:
        conclusion = "need_more"
    elif derived["unit_net_profit"] is not None and derived["unit_net_profit"] > 0:
        conclusion = "shelvable_with_note"
    else:
        conclusion = "not_recommended"

    risk_checks = [
        {"key": "trademark", "label": "商标/侵权初筛", "status": "warn", "note": "需人工确认商标与专利（非法律意见）"},
        {"key": "compliance", "label": "合规认证", "status": "pass", "note": "类目基础认证要求未见明显冲突"},
        {"key": "logistics", "label": "物流适配", "status": "pass", "note": "常规小件物流适配"},
        {"key": "returns", "label": "类目退货率", "status": "warn", "note": "关注退货率对净利影响"},
        {"key": "supply", "label": "供应链", "status": "pass", "note": "可补货"},
        {"key": "competition", "label": "竞争强度", "status": "warn", "note": "同类竞品较多"},
    ]
    evidence = [
        f"候选来源：{candidate.source_type} / {candidate.source_url}",
        f"候选价格：{candidate.price_amount or '未知'} {candidate.currency}",
        f"单件净利测算：{derived['unit_net_profit']}",
    ]
    score = 84 if conclusion == "shelvable_with_note" else 60 if conclusion == "need_more" else 45
    return {
        "status": "generated",
        "conclusion": conclusion,
        "conclusion_label": {
            "shelvable_with_note": "可上架（需人工确认）",
            "shelvable": "可上架",
            "need_more": "需补充输入",
            "not_recommended": "不建议",
        }.get(conclusion, conclusion),
        "suggested_price": str(suggested_price) if suggested_price is not None else None,
        "risk_level": "medium" if conclusion == "shelvable_with_note" else "high",
        "potential_score": score,
        "confidence": "0.82",
        "evidence": evidence,
        "risk_summary": risk_checks,
        "disclaimer": "侵权初筛仅作风险初筛，不构成法律意见；结论需运营人工确认。",
        "model_version": "stub-llm-1",
        "prompt_version": "product.dd.suggestion@1.2.0",
        "generated_at": _now_iso(),
    }


def generate_content_draft(spu: Any, seo: Any, assets: list[Any], instructions: str | None = None) -> dict[str, Any]:
    site_name = seo.site_name or seo.store_code
    title_template = seo.title_template or f"{{product}} | {site_name}"
    seo_title = title_template.replace("{product}", spu.name).replace("{site}", site_name)[:120]
    description = (seo.description_template or f"{spu.name} - {site_name}").replace("{product}", spu.name)[:300]
    keywords = list(seo.keywords or [])
    slug_base = "".join(ch.lower() if ch.isalnum() else "-" for ch in spu.name).strip("-") or "product"
    slug = slug_base + "-" + seo.store_code.lower()
    allowed = assets[:3]
    asset_ids = [a.id for a in allowed]
    blocks = [
        {
            "type": "hero",
            "asset_id": asset_ids[0] if asset_ids else None,
            "text": f"{spu.name} · {', '.join(spu.core_selling_points or [])}".strip(" ·"),
        },
        {
            "type": "features",
            "text": "核心卖点：" + "、".join(spu.core_selling_points or ["高品质", "实用设计"]),
        },
        {
            "type": "details",
            "text": instructions or (f"{spu.name} 细节与规格说明（站点 {seo.store_code} 自动生成草稿）。"),
        },
    ]
    return {
        "title": seo_title,
        "body": {"blocks": blocks},
        "seo": {"title": seo_title, "description": description, "keywords": keywords, "slug": slug},
        "referenced_asset_ids": asset_ids,
        "ai_meta": {
            "model_version": "stub-llm-1",
            "prompt_version": "product.content.draft@1.1.0",
            "confidence": "0.84",
            "evidence": ["商品信息", "站点 SEO 配置"],
        },
    }


def suggest_media_params(spu: Any, current_params: dict[str, Any] | None = None) -> dict[str, Any]:
    points = spu.core_selling_points or ["高性价比", "轻便耐用"]
    return {
        "suggestion": {
            "style_preset": "real_scene",
            "style_extra": "bright natural light, clean modern lifestyle background",
            "background_type": "scene",
            "background_scene": f"适合 {spu.name} 的生活场景，突出 {points[0]}",
            "composition": "center_whitespace",
            "avoid_elements": ["文字乱码", "商品变形", "水印"],
            "aspect_ratio": "1:1",
            "count": 4,
        },
        "evidence": [f"商品卖点：{'、'.join(points)}", f"类目：{spu.category or '未分类'}"],
        "confidence": "0.80",
        "model_version": "stub-llm-1",
        "prompt_version": "product.media.params_suggest@1.0.0",
    }
