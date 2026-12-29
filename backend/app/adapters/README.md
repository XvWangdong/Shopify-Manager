# backend/app/adapters

外部能力适配层：把抓取、LLM、平台网关、Agent 运行时等外部依赖封装成统一接口，当前均以本地 stub/演示数据实现，方便离线开发和测试替换。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识包
- `crawl.py`：抓取适配器。定义 `FetchedItem`、`ADAPTERS`、`get_adapter`、`register_adapter`；内置 `meta_ad_library`、`sellersprite`（MCP 优先、未配置回退 demo）与 `single_url`（真实 HTTP 请求 + SSRF 校验 + HTML/OG/JSON-LD 解析；对登录/反爬/JS 渲染页面返回 `PRODUCT_CRAWL_PARSE_FAILED`）
- `llm.py`：LLM 模拟适配器：尽调 AI 建议、详情页文案草稿、素材生成提示词/候选结果等
- `platform.py`：平台网关 stub：内存记录发布、审批单（`/api/v1/platform/approvals` 使用）、模拟 Shopify 发布/下架成功与失败
- `agent_runtime.py`：Agent 运行时 stub：同步执行 LangGraph 主图、记录运行状态，支持查询/恢复/取消，供 `/api/v1/agent` 使用
