from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.adapters.mcp import mcp_manager
from app.errors import DomainError, business_error
from app.tools.context import ToolContext
from app.tools.specs import ToolSpec

# Tools whose names contain any of these tokens are treated as write/control
# tools and never auto-executed (R3 / human+approval only).
_BLOCKED_TOKENS = (
    "activate",
    "create",
    "update",
    "delete",
    "remove",
    "cancel",
    "refund",
    "write",
    "upload",
    "send",
    "publish",
    "modify",
    "set_budget",
    "status_update",
    "purchase",
    "order",
    "payment",
    "charge",
    "archive",
    "apply",
    "execute",
    "enable",
    "disable",
    "adjust",
    "pause",
    "resume",
    "change_budget",
)

_READ_PATTERN = re.compile(
    r"(^|[._-])(get|list|search|query|fetch|read|detail|details|research|insights|lookup|"
    r"describe|find|discover|scrape|map|parse|analyze|recommend|crawl|check)([._-]|$)",
    re.IGNORECASE,
)

# Known dangerous MCP tool names explicitly pinned to R3 for defense in depth.
_KNOWN_R3_TOOLS = {
    "ads_activate_entity",
    "order-cancel",
    "refund-create",
    "stripe_api_write",
    "sync_listing_to_amazon",
}


@dataclass(frozen=True)
class MCPToolBinding:
    full_name: str
    server: str
    tool_name: str
    description: str
    input_schema: dict[str, Any]
    spec: ToolSpec

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.full_name,
            "server": self.server,
            "tool_name": self.tool_name,
            "description": self.description,
            "input_schema": self.input_schema,
            "spec": self.spec.model_dump(mode="json"),
        }


def is_read_only_mcp_tool(tool_name: str, description: str = "") -> bool:
    lowered = (tool_name or "").lower()
    if lowered in _KNOWN_R3_TOOLS or any(token in lowered for token in _BLOCKED_TOKENS):
        return False
    if any(token in (description or "").lower().split()[:6] for token in ("delete", "create", "update", "modify", "write")):
        return False
    return bool(_READ_PATTERN.search(tool_name or ""))


def classify_mcp_tool(server: str, tool_name: str, description: str = "", *, timeout_ms: int = 30_000) -> ToolSpec:
    read_only = is_read_only_mcp_tool(tool_name, description)
    full_name = f"mcp.{server}.{tool_name}"
    if read_only:
        return ToolSpec(
            name=full_name,
            risk_level="R0",
            auto_executable=True,
            required_permissions=frozenset({"agent:use"}),
            site_scope_required=False,
            approval_policy="none",
            gate_type="none",
            idempotency="not_required",
            timeout_ms=timeout_ms,
        )
    return ToolSpec(
        name=full_name,
        risk_level="R3",
        auto_executable=False,
        required_permissions=frozenset({"agent:use"}),
        site_scope_required=False,
        approval_policy="r3_human_only",
        gate_type="human_confirm",
        idempotency="not_required",
        timeout_ms=timeout_ms,
    )


def parse_mcp_tool_name(full_name: str) -> tuple[str, str]:
    parts = (full_name or "").split(".", 2)
    if len(parts) != 3 or parts[0] != "mcp" or not parts[1] or not parts[2]:
        raise DomainError("AGENT_TOOL_NOT_FOUND", f"非法 MCP 工具名: {full_name}", 404)
    return parts[1], parts[2]


def resolve_mcp_tool(server: str, tool_name: str, *, manager=None) -> MCPToolBinding:
    mgr = manager or mcp_manager
    config = mgr.get_server(server)
    tools = mgr.list_tools_sync(server)
    match = next((t for t in tools if t.name == tool_name), None)
    if match is None:
        raise DomainError("MCP_TOOL_NOT_FOUND", f"MCP 服务 {server} 不存在工具: {tool_name}", 404)
    spec = classify_mcp_tool(
        server,
        match.name,
        match.description or "",
        timeout_ms=int(float(config.timeout_s or 30) * 1000),
    )
    return MCPToolBinding(
        full_name=spec.name,
        server=server,
        tool_name=match.name,
        description=match.description or "",
        input_schema=match.input_schema or {"type": "object", "properties": {}},
        spec=spec,
    )


def list_mcp_tool_specs(*, manager=None, only_configured: bool = True) -> list[dict[str, Any]]:
    mgr = manager or mcp_manager
    out: list[dict[str, Any]] = []
    for cfg in mgr.list_servers():
        if only_configured and not cfg.configured:
            continue
        try:
            tools = mgr.list_tools_sync(cfg.name)
        except DomainError:
            continue
        for tool in tools:
            spec = classify_mcp_tool(cfg.name, tool.name, tool.description or "", timeout_ms=int(float(cfg.timeout_s or 30) * 1000))
            out.append(
                {
                    "name": spec.name,
                    "server": cfg.name,
                    "tool_name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.input_schema or {"type": "object", "properties": {}},
                    "risk_level": spec.risk_level,
                    "auto_executable": spec.auto_executable,
                    "approval_policy": spec.approval_policy,
                    "gate_type": spec.gate_type,
                }
            )
    return out


def invoke_mcp_tool(
    server: str,
    tool_name: str,
    actor,
    arguments: dict[str, Any] | None = None,
    *,
    human_confirmed: bool = False,
    manager=None,
) -> dict[str, Any]:
    mgr = manager or mcp_manager
    spec = classify_mcp_tool(server, tool_name)
    actor.require("agent:use")
    if spec.risk_level != "R0" and not human_confirmed:
        raise business_error(
            "MCP_TOOL_FORBIDDEN",
            f"MCP 写工具 {server}.{tool_name} 需人工确认/审批，不允许自动调用",
        )
    if not spec.auto_executable and not human_confirmed:
        raise business_error("MCP_TOOL_FORBIDDEN", f"MCP 工具 {server}.{tool_name} 不自动执行")
    result = mgr.call_tool_sync(server, tool_name, arguments or {})
    return {
        "server": server,
        "tool_name": tool_name,
        "risk_level": spec.risk_level,
        "is_error": result.get("is_error", False),
        "data": result.get("data"),
        "content": result.get("content", []),
    }


def invoke_mcp_tool_by_name(full_name: str, ctx: ToolContext, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    server, tool_name = parse_mcp_tool_name(full_name)
    spec = classify_mcp_tool(server, tool_name)
    for perm in sorted(spec.required_permissions):
        ctx.actor.require(perm)
    if spec.risk_level == "R3" and not ctx.human_confirmed:
        raise DomainError("AGENT_TOOL_R3_FORBIDDEN", f"MCP R3 工具禁止自动调用: {full_name}", 422)
    if not spec.auto_executable and not ctx.human_confirmed:
        raise DomainError("AGENT_TOOL_FORBIDDEN", f"MCP 工具需要人工确认: {full_name}", 403)
    result = mcp_manager.call_tool_sync(server, tool_name, payload or {})
    return {
        "server": server,
        "tool_name": tool_name,
        "risk_level": spec.risk_level,
        "is_error": result.get("is_error", False),
        "data": result.get("data"),
        "content": result.get("content", []),
    }
