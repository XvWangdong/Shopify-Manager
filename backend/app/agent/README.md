# backend/app/agent

Product Agent 编排层：AgentCard 描述、请求路由、流程状态、校验、5 个业务子流程以及 LangGraph 主图执行（支持人工确认中断与恢复、检查点持久化）。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识包
- `agent_card.py`：`ProductAgentCard` 与单例 `product_agent_card`：名称/版本/12 个可服务页面/5 个子图/6 个 prompt key/工具清单及危险操作策略
- `router.py`：页面到子图映射 `PAGE_TO_SUBGRAPH`、关键词表 `INTENT_KEYWORDS`、`route_request`（direct 显式指定、auto 按关键词/页面默认推断、fallback 兜底）
- `state.py`：`ProductFlowState` TypedDict：运行 ID、会话、身份、页面、Chips、目标、参数、中间任务、审批、中断信息、步骤、结果与错误
- `validators.py`：`validate_route`、`validate_context_page`、`route_for` 等路由与上下文校验
- `subgraphs.py`：5 个子流程 `run_discovery`（选品）、`run_due_diligence_suggestion`（尽调建议）、`run_content_draft`（内容草稿）、`run_asset_generation`（素材生成）、`run_listing_publish`（上架发布），统一由 `execute_subgraph` 分发
- `graph.py`：用 LangGraph 构建主图与 5 个子图，处理 interrupt（人工确认/平台审批）与 resume、检查点保存，供运行时 stub 调用
- `checkpoint.py`：Checkpointer 工厂：默认内存 `InMemorySaver`；开启 `LANGGRAPH_POSTGRES_CHECKPOINTER` 时按 `LANGGRAPH_CHECKPOINTER_SCHEMA` 使用 Postgres Checkpointer，并带缓存与重置方法（测试用）
