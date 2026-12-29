from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.adapters.crawl import meta_ad_library_adapter, sellersprite_adapter
from app.adapters.mcp import MCPManager, MCPServerConfig, mcp_manager
from app.adapters.mcp.config import load_mcp_servers_from_env
from app.auth import ALL_PERMISSIONS, ActorContext
from app.errors import DomainError
from app.tools.context import ToolContext
from app.tools.mcp_tools import (
    classify_mcp_tool,
    invoke_mcp_tool,
    invoke_mcp_tool_by_name,
    is_read_only_mcp_tool,
    list_mcp_tool_specs,
)
from app.tools.registry import invoke_tool

API = "/api/v1/mcp"


@pytest.fixture(autouse=True)
def reset_mcp_env(monkeypatch):
    for key in [
        "MCP_SERVERS_JSON",
        "MCP_SELLERSPRITE_SECRET_KEY",
        "MCP_META_ADS_TOKEN",
        "MCP_META_ADS_ACCESS_TOKEN",
        "MCP_META_ADS_ENABLED",
        "MCP_SELLERSPRITE_ENABLED",
    ]:
        monkeypatch.delenv(key, raising=False)
    yield
    mcp_manager.reload()


def _actor() -> ActorContext:
    return ActorContext(
        user_id="00000000-0000-0000-0000-000000000001",
        roles=frozenset({"admin"}),
        permissions=ALL_PERMISSIONS,
        source="user",
    )


def test_mcp_config_presets_missing_keys_and_env_json(monkeypatch):
    servers = load_mcp_servers_from_env({})
    assert servers["sellersprite"].configured is False
    assert servers["sellersprite"].missing_env == ("MCP_SELLERSPRITE_SECRET_KEY",)
    assert servers["meta_ads"].configured is False
    assert servers["meta_ads"].missing_env == ("MCP_META_ADS_TOKEN",)
    # public metadata must never expose secrets
    for cfg in servers.values():
        public = cfg.public_dict()
        assert "headers" not in public
        assert "secret-key" not in json.dumps(public)
        assert "Authorization" not in json.dumps(public)

    env = {
        "MCP_SELLERSPRITE_SECRET_KEY": "ss-secret",
        "MCP_META_ADS_TOKEN": "meta-token",
        "MCP_SERVERS_JSON": json.dumps(
            {
                "custom": {
                    "transport": "streamable_http",
                    "url": "https://mcp.example.com/mcp",
                    "headers": {"Authorization": "Bearer ${CUSTOM_TOKEN}"},
                    "required_env": ["CUSTOM_TOKEN"],
                }
            }
        ),
        "CUSTOM_TOKEN": "custom-secret",
    }
    servers = load_mcp_servers_from_env(env)
    assert servers["sellersprite"].configured is True
    assert servers["sellersprite"].headers["secret-key"] == "ss-secret"
    assert servers["meta_ads"].configured is True
    assert servers["meta_ads"].headers["Authorization"] == "Bearer meta-token"
    assert servers["custom"].configured is True
    assert servers["custom"].headers["Authorization"] == "Bearer custom-secret"
    public_text = json.dumps([s.public_dict() for s in servers.values()], ensure_ascii=False)
    assert "ss-secret" not in public_text
    assert "meta-token" not in public_text
    assert "custom-secret" not in public_text

    missing = load_mcp_servers_from_env({"MCP_SERVERS_JSON": json.dumps({"c": {"url": "https://x/mcp", "required_env": ["NO_KEY"]}})})
    assert missing["c"].configured is False
    assert missing["c"].missing_env == ("NO_KEY",)


def test_mcp_tool_policy_classification():
    assert is_read_only_mcp_tool("ads_library_search") is True
    assert is_read_only_mcp_tool("asin.detail") is True
    assert is_read_only_mcp_tool("firecrawl_scrape") is True
    assert is_read_only_mcp_tool("product_research") is True
    assert is_read_only_mcp_tool("ads_activate_entity") is False
    assert is_read_only_mcp_tool("order-cancel") is False
    assert is_read_only_mcp_tool("refund-create") is False
    assert is_read_only_mcp_tool("ads_create_campaign") is False

    read_spec = classify_mcp_tool("meta_ads", "ads_library_search")
    assert read_spec.risk_level == "R0"
    assert read_spec.auto_executable is True
    assert read_spec.approval_policy == "none"
    write_spec = classify_mcp_tool("meta_ads", "ads_activate_entity")
    assert write_spec.risk_level == "R3"
    assert write_spec.auto_executable is False
    assert write_spec.approval_policy == "r3_human_only"


def test_mcp_manager_list_call_and_server_management(monkeypatch):
    cfg = MCPServerConfig(name="fake", url="https://mcp.fake/mcp", headers={"Authorization": "Bearer x"})
    mgr = MCPManager({"fake": cfg})
    assert mgr.status()[0]["configured"] is True
    assert "Bearer x" not in json.dumps(mgr.status()[0])
    monkeypatch.setattr(mgr, "list_tools_sync", lambda name, use_cache=True, ttl_s=300.0: [])
    assert mgr.list_tools_sync("fake") == []
    with pytest.raises(DomainError) as exc:
        mgr.get_server("missing")
    assert exc.value.code == "MCP_SERVER_NOT_FOUND"

    unconfigured = MCPManager({"x": MCPServerConfig(name="x", url="https://mcp.x/mcp", missing_env=("KEY",))})
    assert unconfigured.is_configured("x") is False
    with pytest.raises(DomainError) as exc:
        unconfigured.list_tools_sync("x")
    assert exc.value.code == "MCP_SERVER_NOT_CONFIGURED"


def test_mcp_tools_list_invoke_and_gateway(monkeypatch, client):
    tools = [
        SimpleNamespace(
            name="ads_library_search",
            description="search meta ads",
            input_schema={"type": "object", "properties": {"query": {"type": "string"}}},
        ),
        SimpleNamespace(
            name="ads_activate_entity",
            description="activate ad",
            input_schema={"type": "object", "properties": {}},
        ),
    ]
    calls = []

    server_cfg = MCPServerConfig(name="meta_ads", url="https://mcp.meta/ads")
    monkeypatch.setattr(mcp_manager, "status", lambda: [{"name": "meta_ads", "configured": True}])
    monkeypatch.setattr(mcp_manager, "list_servers", lambda: [server_cfg])
    monkeypatch.setattr(mcp_manager, "get_server", lambda name: server_cfg)
    monkeypatch.setattr(mcp_manager, "list_tools_sync", lambda name, use_cache=True, ttl_s=300.0: tools)
    monkeypatch.setattr(
        mcp_manager,
        "call_tool_sync",
        lambda name, tool, args=None, raise_on_error=True: (calls.append((name, tool, args or {})) or {"is_error": False, "data": {"ads": [{"id": "ad-1", "title": "Ad 1"}]}, "content": []}),
    )

    listed = list_mcp_tool_specs()
    names = {item["name"]: item for item in listed}
    assert "mcp.meta_ads.ads_library_search" in names
    assert names["mcp.meta_ads.ads_library_search"]["risk_level"] == "R0"
    assert names["mcp.meta_ads.ads_activate_entity"]["risk_level"] == "R3"

    actor = _actor()
    ok_result = invoke_mcp_tool("meta_ads", "ads_library_search", actor, {"query": "protein"})
    assert ok_result["data"]["ads"][0]["id"] == "ad-1"
    assert calls[0][1] == "ads_library_search"

    with pytest.raises(DomainError) as exc:
        invoke_mcp_tool("meta_ads", "ads_activate_entity", actor, {})
    assert exc.value.code == "MCP_TOOL_FORBIDDEN"
    assert exc.value.http_status == 422

    # Tool Gateway fallback path for dynamically-named MCP tools
    ctx = ToolContext(actor=actor)
    gateway_result = invoke_tool("mcp.meta_ads.ads_library_search", ctx, {"query": "protein"})
    assert gateway_result["data"]["ads"][0]["id"] == "ad-1"
    with pytest.raises(DomainError) as exc:
        invoke_mcp_tool_by_name("mcp.meta_ads.ads_activate_entity", ctx, {})
    assert exc.value.code == "AGENT_TOOL_R3_FORBIDDEN"

    # HTTP endpoints
    resp = client.get(f"{API}/servers")
    assert resp.status_code == 200
    assert resp.json()["data"]["items"][0]["name"] == "meta_ads"
    resp = client.get(f"{API}/servers/meta_ads/tools")
    assert resp.status_code == 200
    assert any(item["name"] == "ads_library_search" for item in resp.json()["data"]["items"])
    resp = client.post(f"{API}/servers/meta_ads/tools/ads_library_search/invoke", json={"arguments": {"query": "protein"}})
    assert resp.status_code == 200
    assert resp.json()["data"]["data"]["ads"][0]["id"] == "ad-1"
    resp = client.post(f"{API}/servers/meta_ads/tools/ads_activate_entity/invoke", json={"arguments": {}})
    assert resp.status_code == 422
    assert resp.json()["code"] == "MCP_TOOL_FORBIDDEN"


def test_real_mcp_stdio_list_and_call():
    server_script = Path(__file__).with_name("mcp_test_server.py")
    cfg = MCPServerConfig(
        name="local",
        transport="stdio",
        command=sys.executable,
        args=(str(server_script),),
        timeout_s=30,
    )
    mgr = MCPManager({"local": cfg})
    tools = mgr.list_tools_sync("local")
    tool_names = {tool.name for tool in tools}
    assert {"read_echo", "write_delete_item"} <= tool_names
    tool = next(t for t in tools if t.name == "read_echo")
    assert "Read back" in tool.description

    result = mgr.call_tool_sync("local", "read_echo", {"text": "hello-mcp"})
    assert result["is_error"] is False
    assert result["data"] == {"echo": "hello-mcp"}

    # Real protocol classification: read tool auto, delete/write tool R3
    assert classify_mcp_tool("local", "read_echo").risk_level == "R0"
    assert classify_mcp_tool("local", "write_delete_item").risk_level == "R3"


def test_crawl_adapters_use_mcp_when_configured(monkeypatch):
    cfg = MCPServerConfig(name="meta_ads", url="https://mcp.meta/ads", headers={"Authorization": "Bearer x"})
    mgr = MCPManager(
        {
            "meta_ads": cfg,
            "sellersprite": MCPServerConfig(name="sellersprite", url="https://mcp.ss/mcp", headers={"secret-key": "x"}),
        }
    )
    monkeypatch.setattr(mcp_manager, "_servers", mgr._servers)
    monkeypatch.setattr(
        mcp_manager,
        "list_tools_sync",
        lambda name, use_cache=True, ttl_s=300.0: [
            SimpleNamespace(
                name="ads_library_search" if name == "meta_ads" else "product_research",
                description="read",
                input_schema={"type": "object", "properties": {"query": {}, "keyword": {}, "limit": {}, "category": {}}},
            )
        ],
    )
    seen = []

    def fake_call(name, tool, args=None, raise_on_error=True):
        seen.append((name, tool, args))
        if name == "meta_ads":
            return {
                "is_error": False,
                "data": {
                    "ads": [
                        {
                            "ad_archive_id": "ad-123",
                            "ad_title": "Viral Protein Powder",
                            "landing_page": "https://brand.example.com/p/1",
                            "snapshot": {"images": ["https://cdn.example.com/1.jpg"]},
                            "price": "$29.99",
                            "currency": "usd",
                            "advertiser": "DemoBrand",
                        }
                    ]
                },
                "content": [],
            }
        return {
            "is_error": False,
            "data": {
                "results": [
                    {
                        "asin": "B0TEST123",
                        "title": "Kitchen Organizer",
                        "price": "12.50",
                        "brand": "SSBrand",
                        "category": "Kitchen",
                        "image_url": "https://cdn.example.com/ss.jpg",
                    }
                ]
            },
            "content": [],
        }

    monkeypatch.setattr(mcp_manager, "call_tool_sync", fake_call)

    meta_items = meta_ad_library_adapter({"keyword": "protein powder", "country": "US"}, 10, 10)
    assert len(meta_items) == 1
    item = meta_items[0]
    assert item.source_item_id == "ad-123"
    assert item.title == "Viral Protein Powder"
    assert item.price_amount == __import__("decimal").Decimal("29.99")
    assert item.currency == "USD"
    assert item.source_url == "https://brand.example.com/p/1"
    assert item.raw["mcp"] is True
    assert seen[0][0] == "meta_ads" and seen[0][1] == "ads_library_search"

    sp_items = sellersprite_adapter({"keyword": "kitchen organizer", "category": "Kitchen"}, 10, 10)
    assert len(sp_items) == 1
    assert sp_items[0].source_item_id == "B0TEST123"
    assert sp_items[0].title == "Kitchen Organizer"
    assert sp_items[0].price_amount == __import__("decimal").Decimal("12.50")
    assert sp_items[0].brand == "SSBrand"
    assert seen[1][0] == "sellersprite" and seen[1][1] == "product_research"
