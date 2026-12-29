from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.agent.router import route_request
from app.agent.validators import validate_route
from app.auth import ActorContext
from app.database import SessionLocal
from app.errors import DomainError
from app.tools import registry as tool_registry
from app.tools.context import ToolContext
from app.tools.registry import invoke_tool
from app.tools.specs import PRODUCT_TOOL_SPECS, ToolSpec

API = "/api/v1/product"


def test_product_tool_specs_are_33_and_valid():
    assert len(PRODUCT_TOOL_SPECS) == 33
    for name, spec in PRODUCT_TOOL_SPECS.items():
        assert spec.name == name
        validated = ToolSpec.model_validate(spec.model_dump())
        assert validated.name == name
        assert "agent:use" not in validated.required_permissions


def test_r3_tool_spec_validation_and_invoke_rejection(monkeypatch, admin_actor):
    with pytest.raises(ValidationError):
        ToolSpec(
            name="product.r3_invalid",
            risk_level="R3",
            auto_executable=True,
            required_permissions=frozenset({"product:write"}),
            approval_policy="r3_human_only",
        )

    spec = ToolSpec(
        name="product.test_r3",
        risk_level="R3",
        auto_executable=False,
        required_permissions=frozenset({"product:read"}),
        approval_policy="r3_human_only",
    )
    monkeypatch.setitem(tool_registry.PRODUCT_TOOL_SPECS, spec.name, spec)
    monkeypatch.setitem(tool_registry.HANDLERS, spec.name, lambda ctx, payload: "should-not-run")

    with pytest.raises(DomainError) as exc_info:
        invoke_tool(spec.name, ToolContext(actor=admin_actor), {})
    assert exc_info.value.code == "AGENT_TOOL_R3_FORBIDDEN"


def test_invoke_search_candidates_tool_available(admin_actor, client):
    with SessionLocal() as db:
        result = invoke_tool(
            "product.search_candidates",
            ToolContext(actor=admin_actor, db=db),
            {},
        )
    assert result["items"] == []
    assert result["total"] == 0
    assert result["page"] == 1


def test_publish_content_tool_human_confirm_gate(admin_actor, client):
    resp = client.post(
        f"{API}/products/manual-uploads",
        json={
            "name": "Gate Product",
            "category": "Home",
            "sku_code": "SKU-GATE-001",
            "cost_price": "3.00",
            "suggested_price": "9.99",
            "core_selling_points": ["lightweight"],
            "reason": "gate test",
        },
    )
    assert resp.status_code == 201
    spu_id = resp.json()["data"]["spu"]["id"]
    resp = client.put(
        f"{API}/sites/store-s01/seo",
        json={
            "store_code": "S01",
            "site_name": "S01 Store",
            "title_template": "{product} | {site}",
            "description_template": "{product} at {site}",
            "keywords": ["gate"],
        },
    )
    assert resp.status_code == 200
    resp = client.post(f"{API}/products/{spu_id}/contents", json={"store_id": "store-s01"})
    assert resp.status_code == 201
    content = resp.json()["data"]

    with SessionLocal() as db:
        with pytest.raises(DomainError) as exc_info:
            invoke_tool(
                "product.publish_content",
                ToolContext(actor=admin_actor, db=db),
                {"content_id": content["id"], "confirmed": True, "version": content["version"]},
            )
        assert exc_info.value.code == "AGENT_TOOL_FORBIDDEN"
        assert exc_info.value.http_status == 403

    with SessionLocal() as db:
        result = invoke_tool(
            "product.publish_content",
            ToolContext(actor=admin_actor, db=db, human_confirmed=True),
            {"content_id": content["id"], "confirmed": True, "version": content["version"]},
        )
    assert result["status"] == "published"
    assert result["id"] == content["id"]


def test_route_request_direct_auto_and_fallback(admin_actor):
    direct = route_request(admin_actor, page="/product-discovery", mode="direct")
    assert direct["mode"] == "direct"
    assert direct["subgraph"] == "discovery"
    assert direct["fallback"] is False
    assert validate_route("/product-discovery", direct["subgraph"]) is True

    auto = route_request(admin_actor, message="帮我做尽调测算，看看毛利", mode="auto")
    assert auto["mode"] == "auto"
    assert auto["subgraph"] == "due_diligence"
    assert auto["fallback"] is False

    fallback = route_request(
        admin_actor,
        page="/unknown-page",
        message="帮我抓取选品",
        mode="direct",
    )
    assert fallback["fallback"] is True
    assert fallback["subgraph"] == "discovery"
    assert "page=/unknown-page" in fallback["reason"]

    clarify = route_request(admin_actor, page="/unknown-page", message="随便聊聊", mode="auto")
    assert clarify["subgraph"] is None
    assert clarify["fallback"] is False


def test_generate_ai_suggestion_via_endpoint(client):
    resp = client.post(
        f"{API}/crawl-tasks",
        headers={"Idempotency-Key": "agent-dd-seed"},
        json={
            "source_type": "meta_ad_library",
            "query": {"keyword": "protein powder"},
            "max_items": 10,
        },
    )
    assert resp.status_code == 202
    task_id = resp.json()["data"]["task_id"]
    preview = client.get(f"{API}/crawl-tasks/{task_id}/preview").json()["data"]["items"]
    confirmed = client.post(
        f"{API}/crawl-tasks/{task_id}/actions/confirm",
        json={"preview_item_ids": [item["id"] for item in preview]},
    )
    assert confirmed.status_code == 200
    candidate_id = confirmed.json()["data"]["candidates"][0]["id"]

    dd = client.post(f"{API}/due-diligences", json={"candidate_id": candidate_id}).json()["data"]
    client.patch(
        f"{API}/due-diligences/{dd['id']}",
        json={
            "product_cost": "6.8",
            "logistics_cost": "2.1",
            "sale_price": "21.99",
            "target_roas": "3.2",
            "platform_fee_pct": "0.03",
            "refund_rate_pct": "0.02",
        },
    )

    resp = client.post(
        f"{API}/due-diligences/{dd['id']}/actions/generate-ai",
        headers={"Idempotency-Key": "generate-ai-1"},
        json={"force": False},
    )
    assert resp.status_code == 202, resp.text
    data = resp.json()["data"]
    assert data["run_id"]
    assert data["poll_url"].startswith("/api/v1/agent/runs/")

    after = client.get(f"{API}/due-diligences/{dd['id']}").json()["data"]
    assert after["ai_suggestion"]["status"] == "generated"
    assert after["ai_suggestion"]["conclusion"] in {
        "shelvable",
        "shelvable_with_note",
        "need_more",
        "not_recommended",
        "unavailable",
    }
    assert after["agent_run_id"] == data["run_id"]
    assert after["risk_checks"]

    evidence = client.get(f"{API}/due-diligences/{dd['id']}/evidence").json()["data"]
    assert evidence["model_version"]
    assert evidence["prompt_version"]
