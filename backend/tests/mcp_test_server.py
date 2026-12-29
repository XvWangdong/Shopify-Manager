from __future__ import annotations

from mcp.server.mcpserver import MCPServer

server = MCPServer("product-mcp-test", version="1.0.0")


@server.tool()
def read_echo(text: str) -> dict:
    """Read back the given text."""
    return {"echo": text}


@server.tool()
def write_delete_item(item_id: str) -> dict:
    """Delete an item (dangerous write)."""
    return {"deleted": item_id}


if __name__ == "__main__":
    server.run("stdio")
