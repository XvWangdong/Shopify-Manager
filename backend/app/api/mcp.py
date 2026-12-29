from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Request
from pydantic import BaseModel, Field

from app.adapters.mcp import mcp_manager
from app.auth import ActorContext, require_perm
from app.envelope import ok
from app.tools.mcp_tools import classify_mcp_tool, invoke_mcp_tool

router = APIRouter(prefix="/api/v1/mcp", tags=["mcp"])


class MCPInvokeRequest(BaseModel):
    arguments: dict[str, Any] = Field(default_factory=dict)


@router.get("/servers")
def list_mcp_servers(
    request: Request,
    actor: ActorContext = Depends(require_perm("product:read")),
):
    return ok(request, {"items": mcp_manager.status()})


@router.post("/servers/reload")
def reload_mcp_servers(
    request: Request,
    actor: ActorContext = Depends(require_perm("product:write")),
):
    mcp_manager.reload()
    return ok(request, {"items": mcp_manager.status()})


@router.get("/servers/{server_name}/tools")
def list_mcp_server_tools(
    request: Request,
    server_name: str,
    actor: ActorContext = Depends(require_perm("product:read")),
):
    tools = mcp_manager.list_tools_sync(server_name)
    items = []
    for tool in tools:
        spec = classify_mcp_tool(server_name, tool.name, tool.description or "")
        item = {
            "server": server_name,
            "name": tool.name,
            "description": tool.description or "",
            "input_schema": tool.input_schema or {"type": "object", "properties": {}},
            "risk_level": spec.risk_level,
            "auto_executable": spec.auto_executable,
            "approval_policy": spec.approval_policy,
            "gate_type": spec.gate_type,
        }
        items.append(item)
    return ok(request, {"server": server_name, "items": items})


@router.post("/servers/{server_name}/tools/{tool_name}/invoke")
def invoke_mcp_server_tool(
    request: Request,
    server_name: str,
    tool_name: str,
    payload: MCPInvokeRequest | None = Body(default=None),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    result = invoke_mcp_tool(server_name, tool_name, actor, (payload.arguments if payload else {}))
    return ok(request, result)
