from decimal import Decimal

from app.services.calc import calculate_dd

KEYS = ["gross_profit", "unit_net_profit", "net_margin", "breakeven_roas", "ad_cost_per_unit"]


def test_empty_inputs_return_null():
    result = calculate_dd({})
    assert result == {key: None for key in KEYS}


def test_missing_required_inputs_return_null():
    result = calculate_dd(
        {
            "product_cost": "6.8",
            "sale_price": "21.99",
            "target_roas": "3.2",
        }
    )
    assert result == {key: None for key in KEYS}


def test_normal_calculation():
    result = calculate_dd(
        {
            "product_cost": "6.8",
            "logistics_cost": "2.1",
            "sale_price": "21.99",
            "target_roas": "3.2",
            "platform_fee_pct": "0.03",
            "refund_rate_pct": "0.02",
        }
    )
    assert result["gross_profit"] == Decimal("13.09")
    assert result["ad_cost_per_unit"] == Decimal("21.99") / Decimal("3.2")
    contribution = Decimal("21.99") - Decimal("6.8") - Decimal("2.1") - Decimal("21.99") * Decimal("0.03") - Decimal("21.99") * Decimal("0.02")
    assert result["unit_net_profit"] == contribution - Decimal("21.99") / Decimal("3.2")
    assert result["net_margin"] == result["unit_net_profit"] / Decimal("21.99")
    assert result["breakeven_roas"] == Decimal("21.99") / contribution


def test_zero_roas_makes_ad_cost_and_net_null():
    result = calculate_dd(
        {
            "product_cost": "6",
            "logistics_cost": "2",
            "sale_price": "20",
            "target_roas": "0",
            "platform_fee_pct": "0",
            "refund_rate_pct": "0",
        }
    )
    assert result["gross_profit"] == Decimal("12")
    assert result["ad_cost_per_unit"] is None
    assert result["unit_net_profit"] is None
    assert result["net_margin"] is None
    assert result["breakeven_roas"] == Decimal("20") / Decimal("12")


def test_zero_price_makes_margin_null():
    result = calculate_dd(
        {
            "product_cost": "1",
            "logistics_cost": "1",
            "sale_price": "0",
            "target_roas": "2",
            "platform_fee_pct": "0.03",
            "refund_rate_pct": "0.02",
        }
    )
    assert result["gross_profit"] == Decimal("-2")
    assert result["ad_cost_per_unit"] == Decimal("0")
    assert result["unit_net_profit"] == Decimal("-2")
    assert result["net_margin"] is None
    assert result["breakeven_roas"] is None


def test_negative_contribution_makes_breakeven_null():
    result = calculate_dd(
        {
            "product_cost": "10",
            "logistics_cost": "2",
            "sale_price": "8",
            "target_roas": "2",
            "platform_fee_pct": "0.02",
            "refund_rate_pct": "0.01",
        }
    )
    assert result["gross_profit"] == Decimal("-4")
    assert result["unit_net_profit"] < 0
    assert result["breakeven_roas"] is None


def test_fee_and_refund_default_to_zero():
    result = calculate_dd(
        {
            "product_cost": "5",
            "logistics_cost": "1",
            "sale_price": "20",
            "target_roas": "4",
        }
    )
    assert result["gross_profit"] == Decimal("14")
    assert result["ad_cost_per_unit"] == Decimal("5")
    assert result["unit_net_profit"] == Decimal("9")
