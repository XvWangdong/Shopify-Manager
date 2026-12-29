# 步骤 03 子任务：T3-AGENT-TOOLS

> 子代理：**F-Agent**；子计划：`./plan.md`；状态文件：`./status.md`；依赖：步骤 01/02 服务契约（可并行开发，集成在步骤 04 验证）
> 文件所有权：仅写 `app/tools/{context,specs,registry,handlers}.py`、`app/agent/{agent_card,router,state,validators,subgraphs}.py`、`app/adapters/agent_runtime.py` 与相关 README；不改步骤 00/01/02 文件。

## 子任务清单

- [x] **T3.1 ToolContext**：`tools/context.py`：`ToolContext(actor, db=None, idempotency_key=None, human_confirmed=False, agent_run_id=None, request_id="", trace_id="")`。
- [x] **T3.2 ToolSpec 与 33 工具**：`tools/specs.py`：`ToolSpec` 字段/校验映射按 plan；`PRODUCT_TOOL_SPECS` 33 个工具（名称见 `implementation-design.md` §4.6；权限/风险/gate/idem/timeout 一致；`generate_content_draft` timeout 60000；`submit_listing_publish` platform_approval auto=True；`precheck_listing_publish` R0；`cancel_*` 可选 R1）。
- [x] **T3.3 Tool Gateway + handlers**：`tools/registry.py` + `tools/handlers.py`：`HANDLERS`/`product_tool` 装饰器/`invoke_tool`（权限、R3、human_confirm/auto 门禁）/`list_auto_tools`/`list_human_gated_tools`；为全部 33 个工具实现 handler，调用步骤 01/02 服务（复用 `ctx.db` 或新 `SessionLocal`；读工具调用读服务；写工具调用对应服务，`ctx.idempotency_key`/`ctx.agent_run_id` 传入）。registry import 时确保 handlers 注册。
- [x] **T3.4 AgentCard**：`agent/agent_card.py`：`ProductAgentCard`（name="product"、display_name="Product Agent"、domain、version、owner、default_pages 12 个商品页面、subgraphs 5 个及版本、prompt_keys、tools/auto_tools/human_gated_tools 属性）+ `product_agent_card`。
- [x] **T3.5 Router**：`agent/router.py`：`route_request(actor, page=None, message="", mode="auto", target_agent=None)`；页面映射（discovery/due_diligence/content_draft/asset_generation/listing_publish）；direct 校验、fallback auto + reason；auto 关键词；`subgraph=None` 澄清；返回字段按 plan。
- [x] **T3.6 Validators/State**：`agent/validators.py`、`agent/state.py`（`ProductFlowState` TypedDict）。
- [x] **T3.7 子图流程**：`agent/subgraphs.py`：`run_discovery`（调 crawl create_task 工具/服务返回 task）、`run_due_diligence_suggestion`（已有 suggestion 且 force=false 返回；调 `adapters.llm.suggest_due_diligence` + `dd_service.save_ai_suggestion`）、`run_content_draft`（调 content generate_draft）、`run_asset_generation`（调 media create_task）、`run_listing_publish`（仅单店，多 item validation error）、`execute_subgraph` 分发。
- [x] **T3.8 本地 Agent 运行时**：`adapters/agent_runtime.py`：`AgentRuntimeStub` + `agent_runtime_stub`：`create_direct_run(actor, agent, subgraph, input_data, idempotency_key)` 幂等（同 key 返回已有 run）、开独立 Session 调 `execute_subgraph`、记录 run（run_id/task_id/status/output/error/poll_url）；DomainError 记录并抛出；其他异常转 `AGENT_RUN_FAILED`；`get_run`；`reset`。
- [x] **T3.9 验证**：`uv run python -m compileall -q app`；自查工具名/风险/权限与 `implementation-design.md` §4.6 一致；补目录 README。
- [x] **T3.10 LangGraph 编排（补齐实现方案欠账）**：`pyproject.toml` 添加 `langgraph`；新增 `app/agent/graph.py`：`StateGraph(ProductFlowState)` 主图 + 5 个编译子图（discovery/due_diligence/content_draft/asset_generation/listing_publish）+ clarify；`InMemorySaver` checkpointer；节点复用 `subgraphs.py` 服务逻辑。
- [x] **T3.11 interrupt/resume**：Discovery 支持 `require_confirm` 时 `interrupt({"interrupt_type":"human_confirm",...})` 并在恢复时确认入库/拒绝；ListingPublish 在审批返回 `approval_ids` 后 `interrupt({"interrupt_type":"approval","approval_id",...})`，恢复后记录 decision。
- [x] **T3.12 AgentRuntimeStub 接入 LangGraph**：`create_direct_run` 调 compiled main graph（thread_id=run_id，幂等/等待状态 `waiting_approval` + interrupt 序列化）；新增 `resume_run(run_id, resume_data)`；保留 `get_run/reset`。
- [x] **T3.13 LangGraph 测试**：`tests/test_langgraph.py`（图结构、checkpointer、Discovery 人工确认 interrupt/resume、Listing 审批 interrupt/resume、尽调 direct run）；`uv run pytest -q` 通过。

## 关键服务契约（读取步骤 01/02 实际实现后适配）

- `crawl_service.create_task(db, actor, CrawlTaskCreate, idempotency_key, agent_run_id=...) -> (task_dict, created)`
- `crawl_service.confirm_task/get_task/list_preview/list_tasks/cancel_task/discard_task/list_raw_artifacts`
- `candidates_service.list_candidates/get_candidate`
- `dd_service.create_dd/get_dd/list_dd/evidence/save_to_library/submit_dd/save_ai_suggestion`
- `catalog_service.list_products/get_product/get_site_seo`
- `content_service.generate_draft(db, actor, spu_id, ContentDraftCreate, agent_run_id=...)`、`get_content/check_content/publish_content`
- `media_service.ai_suggest/create_task/get_task/select_candidate/cancel_task`
- `listing_service.precheck_listing/publish_listings/retry_listing/unpublish_listing/get_listing`
