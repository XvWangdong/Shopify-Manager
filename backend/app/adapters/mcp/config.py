from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True)
class MCPServerConfig:
    name: str
    transport: str = "streamable_http"  # streamable_http | sse | stdio
    url: str | None = None
    headers: dict[str, str] = field(default_factory=dict)
    command: str | None = None
    args: tuple[str, ...] = ()
    env: dict[str, str] = field(default_factory=dict)
    timeout_s: float = 30.0
    enabled: bool = True
    description: str = ""
    missing_env: tuple[str, ...] = ()

    @property
    def configured(self) -> bool:
        if not self.enabled or self.missing_env:
            return False
        if self.transport == "stdio":
            return bool(self.command)
        return bool(self.url)

    def public_dict(self) -> dict[str, Any]:
        """Return non-secret metadata for API/status output."""
        return {
            "name": self.name,
            "transport": self.transport,
            "url": self.url,
            "command": self.command,
            "args": list(self.args),
            "enabled": self.enabled,
            "configured": self.configured,
            "missing_env": list(self.missing_env),
            "description": self.description,
            "timeout_s": self.timeout_s,
            "header_names": sorted(self.headers.keys()),
        }


def _flag(env: Mapping[str, str], name: str, default: bool = False) -> bool:
    raw = env.get(name)
    if raw is None or raw == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _expand_env(value: Any, env: Mapping[str, str]) -> Any:
    if isinstance(value, str):
        out = value
        for key, val in env.items():
            out = out.replace("${" + key + "}", val or "")
        return out
    if isinstance(value, dict):
        return {k: _expand_env(v, env) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand_env(v, env) for v in value]
    return value


def _timeout(env: Mapping[str, str]) -> float:
    try:
        return float(env.get("MCP_HTTP_TIMEOUT_S", "30"))
    except ValueError:
        return 30.0


def _preset_configs(env: Mapping[str, str]) -> dict[str, MCPServerConfig]:
    timeout = _timeout(env)
    servers: dict[str, MCPServerConfig] = {}

    # SellerSprite official Streamable HTTP MCP: header `secret-key`
    ss_key = env.get("MCP_SELLERSPRITE_SECRET_KEY", "")
    servers["sellersprite"] = MCPServerConfig(
        name="sellersprite",
        transport="streamable_http",
        url=env.get("MCP_SELLERSPRITE_URL", "https://mcp.sellersprite.com/v2/mcp"),
        headers={"secret-key": ss_key} if ss_key else {},
        timeout_s=timeout,
        enabled=_flag(env, "MCP_SELLERSPRITE_ENABLED", True),
        description="卖家精灵官方 MCP（asin.detail/asin.list/product_research 等）",
        missing_env=() if ss_key else ("MCP_SELLERSPRITE_SECRET_KEY",),
    )

    # Meta official Ads MCP (ads_library_search etc.)
    meta_token = env.get("MCP_META_ADS_TOKEN", "") or env.get("MCP_META_ADS_ACCESS_TOKEN", "")
    servers["meta_ads"] = MCPServerConfig(
        name="meta_ads",
        transport="streamable_http",
        url=env.get("MCP_META_ADS_URL", "https://mcp.facebook.com/ads"),
        headers={"Authorization": f"Bearer {meta_token}"} if meta_token else {},
        timeout_s=timeout,
        enabled=_flag(env, "MCP_META_ADS_ENABLED", True),
        description="Meta Ads MCP（ads_library_search 等）",
        missing_env=() if meta_token else ("MCP_META_ADS_TOKEN",),
    )

    # Firecrawl MCP (keyless limited or API key)
    fc_key = env.get("MCP_FIRECRAWL_API_KEY", "")
    servers["firecrawl"] = MCPServerConfig(
        name="firecrawl",
        transport="streamable_http",
        url=env.get("MCP_FIRECRAWL_URL", "https://mcp.firecrawl.dev/v2/mcp"),
        headers={"Authorization": f"Bearer {fc_key}"} if fc_key else {},
        timeout_s=timeout,
        enabled=_flag(env, "MCP_FIRECRAWL_ENABLED", False),
        description="Firecrawl MCP（scrape/search/crawl/map）",
    )

    keepa_key = env.get("MCP_KEEPA_API_KEY", "")
    servers["keepa"] = MCPServerConfig(
        name="keepa",
        transport="streamable_http",
        url=env.get("MCP_KEEPA_URL", "https://keepa.com/mcp"),
        headers={"Authorization": f"Bearer {keepa_key}"} if keepa_key else {},
        timeout_s=timeout,
        enabled=_flag(env, "MCP_KEEPA_ENABLED", False),
        description="Keepa MCP（价格/BSR 历史等）",
        missing_env=() if keepa_key else ("MCP_KEEPA_API_KEY",),
    )

    apify_token = env.get("MCP_APIFY_TOKEN", "")
    servers["apify"] = MCPServerConfig(
        name="apify",
        transport="streamable_http",
        url=env.get("MCP_APIFY_URL", "https://mcp.apify.com"),
        headers={"Authorization": f"Bearer {apify_token}"} if apify_token else {},
        timeout_s=timeout,
        enabled=_flag(env, "MCP_APIFY_ENABLED", False),
        description="Apify MCP（actor 调用/数据集）",
        missing_env=() if apify_token else ("MCP_APIFY_TOKEN",),
    )

    # Local stdio MCP (Shopify Dev MCP; optional, no business data)
    servers["shopify_dev"] = MCPServerConfig(
        name="shopify_dev",
        transport="stdio",
        command=env.get("MCP_SHOPIFY_DEV_COMMAND", "npx"),
        args=tuple((env.get("MCP_SHOPIFY_DEV_ARGS", "-y,@shopify/dev-mcp@latest")).split(",")),
        timeout_s=timeout,
        enabled=_flag(env, "MCP_SHOPIFY_DEV_ENABLED", False),
        description="Shopify Dev MCP（文档/schema 校验，非业务数据）",
    )
    return servers


def load_mcp_servers_from_env(env: Mapping[str, str] | None = None) -> dict[str, MCPServerConfig]:
    """Load MCP server configs from environment.

    Precedence: built-in presets (convenience env vars) < ``MCP_SERVERS_JSON``
    entries (same name overrides/extends; new name adds a custom MCP server).
    Secrets are read from env only; never return them in public_dict().
    """
    env = os.environ if env is None else env
    servers = _preset_configs(env)

    raw_json = env.get("MCP_SERVERS_JSON", "").strip()
    if raw_json:
        try:
            parsed = json.loads(raw_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"MCP_SERVERS_JSON 不是合法 JSON: {exc}") from exc
        if isinstance(parsed, dict):
            items = [{"name": key, **value} for key, value in parsed.items() if isinstance(value, dict)]
        elif isinstance(parsed, list):
            items = [item for item in parsed if isinstance(item, dict)]
        else:
            items = []
        for item in items:
            name = str(item.get("name") or "").strip()
            if not name:
                continue
            transport = str(item.get("transport") or item.get("type") or "streamable_http")
            headers = {
                str(k): str(v)
                for k, v in _expand_env(item.get("headers") or {}, env).items()
            }
            server_env = {
                str(k): str(v)
                for k, v in _expand_env(item.get("env") or {}, env).items()
            }
            required_env = tuple(str(x) for x in (item.get("required_env") or []))
            missing_env = tuple(x for x in required_env if not env.get(x))
            args = item.get("args") or []
            servers[name] = MCPServerConfig(
                name=name,
                transport=transport,
                url=str(_expand_env(item["url"], env)) if item.get("url") else None,
                headers=headers,
                command=str(_expand_env(item["command"], env)) if item.get("command") else None,
                args=tuple(str(a) for a in args),
                env=server_env,
                timeout_s=float(item.get("timeout_s") or _timeout(env)),
                enabled=bool(item.get("enabled", True)),
                description=str(item.get("description") or ""),
                missing_env=missing_env,
            )
    return servers
