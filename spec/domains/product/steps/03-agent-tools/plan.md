# 步骤 03 子计划：Product Agent 工具 / 路由 / 子图 / 本地运行时

## 1. 目标

交付商品域 Product Agent 薄代码与 Tool Gateway 注册层：33 个工具规格与处理器、人工门禁校验、AgentCard、direct/auto 路由、5 个子图流程函数、以及本地的 `AgentRuntimeStub`（供 `/due-diligences/{id}/actions/generate-ai` 等调用）。

## 2. 依据

- **PRD US-13 / F1–F5**：AI 解析置信度；尽调 AI 建议（定价/风险/依据/置信度；侵权初筛非法律意见）；内容草稿与素材参数 AI 建议；AI 输出必须人工确认/采纳；AI 不自动发布/上线。
- **Agent 设计**：`../agent-design.md` §3（域 Agent 薄代码）、§4（direct/auto 路由）、§5.1（Product 5 子图）、§6（Tool Gateway 风险分级 R0–R3）、§9（human-in-the-loop）。
- **实现方案**：`../implementation-design.md` §4.1–§4.10（AgentCard、路由、State、5 子图、33 工具清单、ToolSpec 映射、Prompt key、事件映射）。
- **前端设计**：`../../../ui-draft/page-designs.md` 3.2 页面动作与 6 Agent 嵌入规范（Agent 建议卡/任务卡/审批卡；AI 生成标注）。
- **API**：`../api-design.md` §3.2 `generate-ai` 返回 `{run_id, task_id, status, poll_url}`；`../agent-api-design.md` 内部 run 契约。

## 3. 交付物与文件

- `app/tools/context.py`：`ToolContext`
- `app/tools/specs.py`：`ToolSpec`（平台 `approval_policy: none|required|r3_human_only`；`gate_type: none|human_confirm|platform_approval`；`idempotency` 默认 `not_required`；映射校验）+ `PRODUCT_TOOL_SPECS` 33 个工具。
- `app/tools/registry.py` + `handlers.py`：`HANDLERS`、`product_tool` 装饰器、`invoke_tool(name, ctx, payload)`（权限/R3/人工确认/自动执行门禁）、`list_auto_tools`、`list_human_gated_tools`；handlers 调步骤 01/02 服务。
- `app/agent/agent_card.py`：`ProductAgentCard` + `product_agent_card`。
- `app/agent/router.py`：`route_request`（direct page→子图、失败 fallback；auto 关键词→子图；clarify）。
- `app/agent/state.py`、`validators.py`、`subgraphs.py`：`ProductFlowState`；`run_discovery`、`run_due_diligence_suggestion`、`run_content_draft`、`run_asset_generation`、`run_listing_publish`（仅单店）、`execute_subgraph`。
- `app/adapters/agent_runtime.py`：`AgentRuntimeStub` + `agent_runtime_stub`（`create_direct_run` 幂等/同步执行/`get_run`/`reset`）。

## 4. 关键约束

1. **风险/门禁**：商品域无 R3；R0 只读自动；R1 草稿/建议自动；R2 受控工具（`confirm_crawl_import`、`save_due_diligence_to_library`、`submit_due_diligence`、`publish_content`、`select_media_candidate`、`retry_listing_publish`、`request_unpublish_listing` 为 `human_confirm`/auto=False；`submit_listing_publish` 为 `platform_approval`/auto=True，仅创建审批单，不直接外部发布）。
2. **ToolSpec 映射校验**：R0/R1→`approval_policy=none`；R2→`required` 且 `gate_type!=none`；R3→`r3_human_only` 且 auto=False；导入时校验失败抛异常。
3. **工具调用**：`invoke_tool` 逐权限 `actor.require`；`human_confirm` 且 `ctx.human_confirmed=False` → `DomainError("AGENT_TOOL_FORBIDDEN",...,403)`；未 auto 且未确认拒绝；R3 → `AGENT_TOOL_R3_FORBIDDEN`（422）。
4. **AI 建议落库**：`run_due_diligence_suggestion` 已有 suggestion 且 `force=false` 返回；否则 `suggest_due_diligence` + `dd_service.save_ai_suggestion`；不得改运营字段。
5. **响应**：`route_request` 返回 `{mode, routed_agent:"product", agent_name:"Product Agent", subgraph, reason, fallback}`；`create_direct_run` 返回 `{run_id, task_id, status, poll_url, output}`。

## 4.1 LangGraph 落地补充（2026-12-28 下一步补齐）

按 `implementation-design.md` §4.5/§4.7 接入真实 LangGraph：

- `app/agent/graph.py`：主图（条件路由到 5 个子图节点 + clarify）与 5 个编译子图（discovery/due_diligence/content_draft/asset_generation/listing_publish）；`InMemorySaver` 作为本地 checkpointer（生产替换 Postgres Checkpointer）；`thread_id=run_id`。
- interrupt/resume：Discovery 在 `require_confirm=true` 时 `interrupt` 等人工确认，恢复后确认/拒绝；ListingPublish 在需要审批时 `interrupt` 等 `approval_id`，恢复后记录 decision；`AgentRuntimeStub.resume_run` 用 `Command(resume=...)` 恢复。
- `AgentRuntimeStub.create_direct_run` 改为调用编译后的主图，仍保持原返回结构与幂等键；等待人工时状态为 `waiting_approval`，附 `interrupt` 载荷。
- 测试：`tests/test_langgraph.py` 覆盖图结构、checkpointer、两处 interrupt/resume 与尽调 direct run。

## 5. 验收

- `PRODUCT_TOOL_SPECS` 33 个，全部通过 ToolSpec 映射校验；`AgentCard.tools/auto_tools/human_gated_tools` 与之一致。
- `invoke_tool("product.search_candidates", R0 ctx, {})` 可用；未确认调用 `product.publish_content` 被拒，`human_confirmed=True` 通过门禁（业务校验仍生效）。
- 路由：direct 合法页面→子图；非法页面回退 auto + reason；auto 意图关键词正确路由；不可判定返回 subgraph=None。
- `agent_runtime_stub.create_direct_run(agent="product", subgraph="due_diligence", input_data={"due_diligence_id":...})` 生成 `ai_suggestion` 写入尽调并返回状态。
