from __future__ import annotations

from decimal import Decimal
from typing import Any


def _d(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    return value if isinstance(value, Decimal) else Decimal(str(value))


def calculate_dd(inputs: dict[str, Any]) -> dict[str, Decimal | None]:
    """Deterministic due-diligence calculations shared by API and Agent.

    All derived fields are NULL when required inputs are missing.
    """
    price = _d(inputs.get("sale_price"))
    product_cost = _d(inputs.get("product_cost"))
    logistics_cost = _d(inputs.get("logistics_cost"))
    target_roas = _d(inputs.get("target_roas"))
    fee_pct = _d(inputs.get("platform_fee_pct")) or Decimal("0")
    refund_pct = _d(inputs.get("refund_rate_pct")) or Decimal("0")

    keys = ["gross_profit", "unit_net_profit", "net_margin", "breakeven_roas", "ad_cost_per_unit"]
    if price is None or product_cost is None or logistics_cost is None or target_roas is None:
        return {k: None for k in keys}

    gross = price - product_cost - logistics_cost
    fee = price * fee_pct
    refund = price * refund_pct
    contribution = price - product_cost - logistics_cost - fee - refund
    ad_cost = price / target_roas if target_roas != 0 else None
    net = contribution - ad_cost if ad_cost is not None else None
    margin = (net / price) if (net is not None and price != 0) else None
    breakeven = (price / contribution) if contribution > 0 else None
    return {
        "gross_profit": gross,
        "unit_net_profit": net,
        "net_margin": margin,
        "breakeven_roas": breakeven,
        "ad_cost_per_unit": ad_cost,
    }
