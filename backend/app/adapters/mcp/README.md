# app/adapters/mcp

商品域 MCP（Model Context Protocol）客户端与服务注册适配层。

## 文件

- `__init__.py`：导出 `mcp_manager`、`MCPManager`、`MCPServerConfig` 等。
- `config.py`：从环境变量加载 MCP 服务配置（内置卖家精灵/Meta Ads/Firecrawl/Keepa/Apify/Shopify Dev 预设 + `MCP_SERVERS_JSON` 自定义）；缺失 key 时标记 `configured=false`，不在状态中泄漏密钥。
- `client.py`：基于官方 `mcp` SDK 的 MCP 客户端与管理器：
  - 传输：`streamable_http`（默认，支持自定义 Header：如卖家精灵 `secret-key`、Bearer Token）、`sse`、`stdio`；
  - 能力：`list_servers/status`、`is_configured`、`list_tools_sync`、`call_tool_sync`；
  - 超时/错误码：`MCP_SERVER_NOT_FOUND`(404)、`MCP_SERVER_NOT_CONFIGURED`(503)、`MCP_TIMEOUT`(503)、`MCP_TRANSPORT_ERROR`(503)、`MCP_TOOL_ERROR`(422)。

## 环境变量（key 后续加入 `.env` / 环境变量，不要提交仓库）

见 `backend/.env.example`：
- `MCP_SELLERSPRITE_URL` / `MCP_SELLERSPRITE_SECRET_KEY`（Header `secret-key`）
- `MCP_META_ADS_URL` / `MCP_META_ADS_TOKEN`（Bearer）
- `MCP_FIRECRAWL_URL` / `MCP_FIRECRAWL_API_KEY`
- `MCP_KEEPA_URL` / `MCP_KEEPA_API_KEY`
- `MCP_APIFY_URL` / `MCP_APIFY_TOKEN`
- `MCP_SHOPIFY_DEV_ENABLED`（stdio: `npx -y @shopify/dev-mcp@latest`）
- `MCP_SERVERS_JSON`：自定义 MCP 服务（支持 `${ENV}` 占位符）

商品域抓取适配器（`app/adapters/crawl.py`）在对应 MCP 服务 `configured=true` 时优先走 MCP，否则回退本地 demo 适配器（便于无 key 的开发/测试）。
