from __future__ import annotations

import asyncio
import json
import os
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable

from mcp import ClientSession
from mcp.client.sse import sse_client
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.client.streamable_http import streamable_http_client

from app.adapters.mcp.config import MCPServerConfig, load_mcp_servers_from_env
from app.errors import DomainError


@dataclass
class MCPToolInfo:
    server: str
    name: str
    description: str = ""
    input_schema: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "server": self.server,
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema or {"type": "object", "properties": {}},
        }


def _unwrap_exception(exc: BaseException) -> BaseException:
    # anyio TaskGroup / ExceptionGroup may wrap the real transport error.
    if isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        return _unwrap_exception(exc.exceptions[0])
    return exc


def _run_sync(coro_factory: Callable[[], Any], timeout_s: float) -> Any:
    async def _runner():
        return await asyncio.wait_for(coro_factory(), timeout=timeout_s)

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        try:
            return asyncio.run(_runner())
        except (asyncio.TimeoutError, TimeoutError) as exc:
            raise DomainError("MCP_TIMEOUT", f"MCP 调用超时（>{timeout_s}s）", 503) from exc
        except DomainError:
            raise
        except Exception as exc:  # noqa: BLE001
            real = _unwrap_exception(exc)
            raise DomainError("MCP_TRANSPORT_ERROR", f"MCP 通信失败: {real}", 503) from exc

    # Called from within a running event loop: run the coroutine on a worker thread.
    result: list[Any] = []
    errors: list[BaseException] = []

    def _thread_target() -> None:
        try:
            result.append(asyncio.run(_runner()))
        except BaseException as exc:  # noqa: BLE001
            errors.append(exc)

    thread = threading.Thread(target=_thread_target, daemon=True)
    thread.start()
    thread.join(timeout_s + 2)
    if errors:
        real = _unwrap_exception(errors[0])
        if isinstance(real, DomainError):
            raise real
        if isinstance(real, (asyncio.TimeoutError, TimeoutError)):
            raise DomainError("MCP_TIMEOUT", f"MCP 调用超时（>{timeout_s}s）", 503) from real
        raise DomainError("MCP_TRANSPORT_ERROR", f"MCP 通信失败: {real}", 503) from real
    if not result:
        raise DomainError("MCP_TIMEOUT", f"MCP 调用超时（>{timeout_s}s）", 503)
    return result[0]


async def _with_session(config: MCPServerConfig, fn: Callable[[ClientSession], Any]) -> Any:
    timeout = float(config.timeout_s or 30.0)
    if config.transport == "stdio":
        if not config.command:
            raise DomainError("MCP_SERVER_NOT_CONFIGURED", f"MCP server {config.name} 缺少 command", 503)
        env = {**os.environ, **config.env} if config.env else None
        params = StdioServerParameters(
            command=config.command,
            args=list(config.args),
            env=env,
        )
        async with stdio_client(params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream, read_timeout_seconds=timeout) as session:
                await session.initialize()
                return await fn(session)

    if not config.url:
        raise DomainError("MCP_SERVER_NOT_CONFIGURED", f"MCP server {config.name} 缺少 url", 503)

    if config.transport == "sse":
        async with sse_client(
            config.url,
            headers=dict(config.headers),
            timeout=timeout,
            sse_read_timeout=max(timeout, 300.0),
        ) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream, read_timeout_seconds=timeout) as session:
                await session.initialize()
                return await fn(session)

    # Default: Streamable HTTP (MCP 2.x). HTTP headers (e.g. secret-key/Bearer) attach to httpx2 client.
    import httpx2

    async with httpx2.AsyncClient(headers=dict(config.headers), timeout=timeout) as http_client:
        async with streamable_http_client(config.url, http_client=http_client) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream, read_timeout_seconds=timeout) as session:
                await session.initialize()
                return await fn(session)


def _normalize_call_result(result: Any) -> dict[str, Any]:
    is_error = bool(getattr(result, "is_error", False))
    structured = getattr(result, "structured_content", None)
    content_items = list(getattr(result, "content", []) or [])
    texts: list[str] = []
    for item in content_items:
        text = getattr(item, "text", None)
        if text is not None:
            texts.append(str(text))
        elif isinstance(item, dict) and "text" in item:
            texts.append(str(item["text"]))
    if structured is not None:
        data: Any = structured
    elif len(texts) == 1:
        try:
            data = json.loads(texts[0])
        except json.JSONDecodeError:
            data = texts[0]
    elif texts:
        data = texts
    else:
        data = None
    return {"is_error": is_error, "data": data, "content": texts, "structured_content": structured}


class MCPManager:
    """Configuration-driven MCP client manager.

    Keys/URLs come from environment variables (see config.py / .env.example). A
    server with missing credentials is reported as configured=False; callers
    can gracefully fall back (dev demo adapters) or raise MCP_SERVER_NOT_CONFIGURED.
    """

    def __init__(self, servers: dict[str, MCPServerConfig] | None = None) -> None:
        self._servers: dict[str, MCPServerConfig] = dict(servers) if servers is not None else load_mcp_servers_from_env()
        self._tools_cache: dict[str, tuple[float, list[MCPToolInfo]]] = {}
        self._lock = threading.RLock()

    def reload(self) -> dict[str, MCPServerConfig]:
        with self._lock:
            self._servers = load_mcp_servers_from_env()
            self._tools_cache.clear()
            return dict(self._servers)

    def set_servers(self, servers: dict[str, MCPServerConfig]) -> None:
        with self._lock:
            self._servers = dict(servers)
            self._tools_cache.clear()

    def list_servers(self) -> list[MCPServerConfig]:
        with self._lock:
            return list(self._servers.values())

    def get_server(self, name: str) -> MCPServerConfig:
        with self._lock:
            config = self._servers.get(name)
        if config is None:
            raise DomainError("MCP_SERVER_NOT_FOUND", f"MCP 服务不存在: {name}", 404)
        return config

    def status(self) -> list[dict[str, Any]]:
        return [cfg.public_dict() for cfg in self.list_servers()]

    def is_configured(self, name: str) -> bool:
        try:
            return self.get_server(name).configured
        except DomainError:
            return False

    def list_tools_sync(self, name: str, *, use_cache: bool = True, ttl_s: float = 300.0) -> list[MCPToolInfo]:
        config = self.get_server(name)
        if not config.configured:
            missing = ", ".join(config.missing_env) if config.missing_env else f"enabled={config.enabled}"
            raise DomainError("MCP_SERVER_NOT_CONFIGURED", f"MCP 服务 {name} 未配置（{missing}）", 503)
        with self._lock:
            cached = self._tools_cache.get(name)
            if use_cache and cached and time.time() - cached[0] < ttl_s:
                return list(cached[1])

        async def _list():
            async def _fn(session: ClientSession):
                return await session.list_tools()

            return await _with_session(config, _fn)

        result = _run_sync(_list, config.timeout_s)
        tools: list[MCPToolInfo] = []
        for tool in getattr(result, "tools", []) or []:
            schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None)
            if schema is not None and not isinstance(schema, dict):
                schema = dict(schema) if hasattr(schema, "items") else None
            tools.append(
                MCPToolInfo(
                    server=name,
                    name=str(getattr(tool, "name", "")),
                    description=str(getattr(tool, "description", "") or ""),
                    input_schema=schema if isinstance(schema, dict) else None,
                )
            )
        with self._lock:
            self._tools_cache[name] = (time.time(), tools)
        return list(tools)

    def call_tool_sync(
        self,
        name: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        *,
        raise_on_error: bool = True,
    ) -> dict[str, Any]:
        config = self.get_server(name)
        if not config.configured:
            missing = ", ".join(config.missing_env) if config.missing_env else f"enabled={config.enabled}"
            raise DomainError("MCP_SERVER_NOT_CONFIGURED", f"MCP 服务 {name} 未配置（{missing}）", 503)

        async def _call():
            async def _fn(session: ClientSession):
                return await session.call_tool(tool_name, arguments or {})

            return await _with_session(config, _fn)

        result = _run_sync(_call, config.timeout_s)
        normalized = _normalize_call_result(result)
        if normalized["is_error"] and raise_on_error:
            message = normalized["data"]
            if not isinstance(message, str):
                message = json.dumps(message, ensure_ascii=False, default=str)
            raise DomainError("MCP_TOOL_ERROR", f"MCP 工具 {tool_name} 执行失败: {message[:500]}", 422)
        return normalized


mcp_manager = MCPManager()


def reset_mcp_manager() -> None:
    mcp_manager.reload()
