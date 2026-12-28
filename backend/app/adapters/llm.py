from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from app.services.calc import calculate_dd


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _fmt_decimal(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return format(value, "f")
    return str(value)


def _asset_id(asset: Any) -> str | None:
    if asset is None:
        return None
    if isinstance(asset, dict):
        return asset.get("id")
    return getattr(asset, "id", None)


def suggest_due_diligence(candidate: Any, dd: Any) -> dict[str, Any]:
    inputs = {
        "product_cost": getattr(dd, "product_cost", None),
        "logistics_cost": getattr(dd, "logistics_cost", None),
        "sale_price": getattr(dd, "sale_price", None),
        "target_roas": getattr(dd, "target_roas", None),
        "platform_fee_pct": getattr(dd, "platform_fee_pct", None),
        "refund_rate_pct": getattr(dd, "refund_rate_pct", None),
    }
    derived = calculate_dd(inputs)

    product_cost = inputs["product_cost"]
    logistics_cost = inputs["logistics_cost"]
    sale_price = inputs["sale_price"]
    target_roas = inputs["target_roas"]

    if product_cost is None or sale_price is None or target_roas is None:
        conclusion = "need_more"
    else:
        unit_net_profit = derived.get("unit_net_profit")
        if unit_net_profit is not None and unit_net_profit > 0:
            conclusion = "shelvable_with_note"
        else:
            conclusion = "not_recommended"

    suggested_price = sale_price or getattr(candidate, "price_amount", None)
    if suggested_price is None and product_cost is not None:
        suggested_price = (product_cost + (logistics_cost or Decimal("0"))) * Decimal("3")

    conclusion_label = {
        "shelvable_with_note": "可上架（需人工确认）",
        "shelvable": "可上架",
        "need_more": "需补充输入",
        "not_recommended": "不建议",
    }.get(conclusion, conclusion)

    risk_summary = [
        {"key": "trademark", "label": "商标/侵权初筛", "status": "warn", "note": "需人工确认商标与专利（非法律意见）"},
        {"key": "compliance", "label": "合规认证", "status": "pass", "note": "类目基础认证要求未见明显冲突"},
        {"key": "logistics", "label": "物流适配", "status": "pass", "note": "常规小件物流适配"},
        {"key": "returns", "label": "退货率", "status": "warn", "note": "关注退货率对净利影响"},
        {"key": "supply", "label": "供应链", "status": "pass", "note": "可补货"},
        {"key": "competition", "label": "竞争强度", "status": "warn", "note": "同类竞品较多"},
    ]
    evidence = [
        f"候选来源：{getattr(candidate, 'source_type', '')} / {getattr(candidate, 'source_url', '')}",
        f"候选价格：{getattr(candidate, 'price_amount', None) or '未知'} {getattr(candidate, 'currency', '')}",
        f"单件净利测算：{_fmt_decimal(derived.get('unit_net_profit')) or 'NULL'}",
    ]
    potential_score = 84 if conclusion == "shelvable_with_note" else 60 if conclusion == "need_more" else 45
    risk_level = "medium" if conclusion in {"shelvable_with_note", "need_more"} else "high"

    return {
        "status": "generated",
        "conclusion": conclusion,
        "conclusion_label": conclusion_label,
        "suggested_price": _fmt_decimal(suggested_price),
        "risk_level": risk_level,
        "potential_score": potential_score,
        "confidence": "0.82",
        "evidence": evidence,
        "risk_summary": risk_summary,
        "disclaimer": "侵权初筛仅作风险初筛，不构成法律意见；结论需运营人工确认。",
        "model_version": "stub-llm-1",
        "prompt_version": "product.dd.suggestion@1.2.0",
        "generated_at": _now_iso(),
    }


def _render(template: str | None, spu: Any, site_name: str, default: str) -> str:
    text = template or default
    name = getattr(spu, "name", "") or ""
    return text.replace("{product}", name).replace("{site}", site_name)


def generate_content_draft(
    spu: Any,
    seo_cfg: Any,
    assets: list[Any],
    instructions: str | None = None,
) -> dict[str, Any]:
    site_name = getattr(seo_cfg, "site_name", None) or getattr(seo_cfg, "store_code", "") or ""
    store_code = getattr(seo_cfg, "store_code", "") or ""
    name = getattr(spu, "name", "") or ""

    title = _render(
        getattr(seo_cfg, "title_template", None),
        spu,
        site_name,
        f"{name} | {site_name}",
    )[:120]
    description = _render(
        getattr(seo_cfg, "description_template", None),
        spu,
        site_name,
        f"{name} - {site_name}",
    )[:300]
    keywords = list(getattr(seo_cfg, "keywords", None) or [])

    slug_base = "".join(ch.lower() if ch.isalnum() else "-" for ch in name).strip("-") or "product"
    while "--" in slug_base:
        slug_base = slug_base.replace("--", "-")
    suffix = store_code.lower()
    slug = f"{slug_base}-{suffix}" if suffix else slug_base
    slug = slug[:120]

    allowed = list(assets or [])[:3]
    referenced_asset_ids = [aid for aid in (_asset_id(a) for a in allowed) if aid]
    hero_asset_id = referenced_asset_ids[0] if referenced_asset_ids else None
    points = list(getattr(spu, "core_selling_points", None) or [])
    hero_text = f"{name} · {', '.join(points)}".strip(" ·") if points else name
    blocks = [
        {"type": "hero", "asset_id": hero_asset_id, "text": hero_text},
        {"type": "features", "text": "核心卖点：" + "、".join(points or ["高品质", "实用设计"])},
        {
            "type": "details",
            "text": instructions or f"{name} 细节与规格说明（站点 {store_code} 自动生成草稿）。",
        },
    ]

    return {
        "title": title,
        "body": {"blocks": blocks},
        "seo": {
            "title": title,
            "description": description,
            "keywords": keywords,
            "slug": slug,
        },
        "referenced_asset_ids": referenced_asset_ids,
        "ai_meta": {
            "model_version": "stub-llm-1",
            "prompt_version": "product.content.draft@1.1.0",
            "confidence": "0.84",
            "evidence": ["商品信息", "站点 SEO 配置", "已入库素材"],
        },
    }


def suggest_media_params(spu: Any, current_params: dict[str, Any] | None = None) -> dict[str, Any]:
    points = list(getattr(spu, "core_selling_points", None) or []) or ["高性价比", "轻便耐用"]
    evidence = [
        f"商品卖点：{'、'.join(str(p) for p in points)}",
        f"类目：{getattr(spu, 'category', None) or '未分类'}",
    ]
    if current_params:
        evidence.append(f"当前参数键：{', '.join(sorted(str(k) for k in current_params.keys()))}")

    return {
        "suggestion": {
            "style_preset": "real_scene",
            "style_extra": "bright natural light, clean modern lifestyle background",
            "background_type": "scene",
            "background_scene": f"适合 {getattr(spu, 'name', '')} 的生活场景，突出 {points[0]}",
            "composition": "center_whitespace",
            "avoid_elements": ["文字乱码", "商品变形", "水印"],
            "aspect_ratio": "1:1",
            "count": 4,
        },
        "evidence": evidence,
        "confidence": "0.80",
        "model_version": "stub-llm-1",
        "prompt_version": "product.media.params_suggest@1.0.0",
    }


__all__ = ["suggest_due_diligence", "generate_content_draft", "suggest_media_params"]
