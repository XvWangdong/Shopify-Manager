# backend/app/adapters

外部能力适配层：把抓取、LLM、平台网关、Agent 运行时等外部依赖封装成统一接口，当前均以本地 stub/演示数据实现，方便离线开发和测试替换。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识包
- `crawl.py`：抓取适配器。定义 `FetchedItem`、`ADAPTERS`、`get_adapter`、`register_adapter`；内置 `meta_ad_library`、`sellersprite`（MCP 优先、未配置回退 demo）与 `single_url`（通用页面抓取：Firecrawl MCP 优先、回退 httpx + SSRF 校验；抽取标题/meta/JSON-LD/正文/图片后交 LLM 解析商品，未配置 LLM 时回退启发式提取；无有效商品信息返回 `PRODUCT_CRAWL_PARSE_FAILED`）
- `llm.py`：LLM 适配器：OpenAI 兼容接口解析通用商品页面（`parse_product_page`），以及尽调 AI 建议、详情页文案草稿、素材生成提示词/候选结果等（`LLM_STUB=true` 时为模拟输出）
- `platform.py`：平台网关 stub：内存记录发布、审批单（`/api/v1/platform/approvals` 使用）、模拟 Shopify 发布/下架成功与失败
- `agent_runtime.py`：Agent 运行时 stub：同步执行 LangGraph 主图、记录运行状态，支持查询/恢复/取消，供 `/api/v1/agent` 使用
