from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.errors import DomainError
from app.tools.context import ToolContext
from app.tools.specs import PRODUCT_TOOL_SPECS, ToolSpec

HANDLERS: dict[str, Callable[[ToolContext, dict[str, Any]], Any]] = {}


def product_tool(name: str) -> Callable[[Callable[[ToolContext, dict[str, Any]], Any]], Callable[[ToolContext, dict[str, Any]], Any]]:
    def _decorator(fn: Callable[[ToolContext, dict[str, Any]], Any]) -> Callable[[ToolContext, dict[str, Any]], Any]:
        HANDLERS[name] = fn
        return fn

    return _decorator


def invoke_tool(name: str, ctx: ToolContext, payload: dict[str, Any] | None = None) -> Any:
    spec = PRODUCT_TOOL_SPECS.get(name)
    if spec is None:
        if name.startswith("mcp."):
            from app.tools.mcp_tools import invoke_mcp_tool_by_name

            return invoke_mcp_tool_by_name(name, ctx, payload or {})
        raise DomainError("AGENT_TOOL_NOT_FOUND", f"工具不存在: {name}", 404)
    handler = HANDLERS.get(name)
    if handler is None:
        raise DomainError("AGENT_TOOL_NOT_FOUND", f"工具处理器未实现: {name}", 404)
    for permission in sorted(spec.required_permissions):
        ctx.actor.require(permission)
    if spec.risk_level == "R3":
        raise DomainError("AGENT_TOOL_R3_FORBIDDEN", f"R3 工具禁止自动调用: {name}", 422)
    if spec.gate_type == "human_confirm" and not ctx.human_confirmed:
        raise DomainError("AGENT_TOOL_FORBIDDEN", f"工具需要人工确认: {name}", 403)
    if not spec.auto_executable and not ctx.human_confirmed:
        raise DomainError("AGENT_TOOL_FORBIDDEN", f"工具不可自动执行: {name}", 403)
    return handler(ctx, payload or {})


def list_auto_tools() -> list[str]:
    return [name for name, spec in PRODUCT_TOOL_SPECS.items() if spec.auto_executable]


def list_human_gated_tools() -> list[str]:
    return [
        name
        for name, spec in PRODUCT_TOOL_SPECS.items()
        if spec.gate_type == "human_confirm" or not spec.auto_executable
    ]


def get_tool_spec(name: str) -> ToolSpec | None:
    return PRODUCT_TOOL_SPECS.get(name)


import app.tools.handlers  # noqa: E402,F401  # 确保 handlers 注册
