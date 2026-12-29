# backend/app/tools

Product Agent 工具网关（Tool Gateway）注册与执行层：统一管理 33 个产品域工具的规格、风险等级、权限校验、人工确认门槛与实际处理函数。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识包
- `context.py`：`ToolContext`：当前用户、可选数据库会话、人工确认标记、agent_run_id、request_id/trace_id
- `specs.py`：`ToolSpec` 定义与校验、`PRODUCT_TOOL_SPECS`（33 个产品域工具：风险等级 R0/R1/R2/R3、是否可自动执行、所需权限）
- `registry.py`：`HANDLERS` 处理器注册表、`product_tool` 装饰器、`invoke_tool` 统一入口（权限/风险等级/人工确认/自动执行门槛）、`list_auto_tools`、`list_human_gated_tools`，并在导入时校验处理器与规格一致
- `handlers.py`：33 个工具的具体实现，复用步骤 01/02 的服务；无外部 `ctx.db` 时自行创建 `SessionLocal`
