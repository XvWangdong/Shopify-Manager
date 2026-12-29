# 步骤 05 子任务：T5-INTEGRATION-ACCEPTANCE

> 子计划：`./plan.md`；上级：`../README.md`；状态：`../status.md`
> 文件所有权：仅创建/修改本任务列出的集成/兼容/验收/文档文件；不改阶段 00–04 业务语义（发现缺陷返回对应阶段修复并记录）。

## 任务清单

- [ ] **T5.1 启动与路由收尾检查**（依赖 T5.2 的 `compat.py`；先完成 T5.2 或同批实现后执行最终核对）
  - 文件：`backend/app/main.py`
  - 核对并按 `plan.md` §4 挂载：`shared_files.router`、`shared_audit.router` 到 `/api/v1/platform`（`include_in_schema=False`）；`shared_compat.router`（仅 `GET /stores`）到 `/api/v1/platform`（`include_in_schema=False`）；注册 `DeprecationMiddleware`；确认共享全部路由已挂载（`shared_codes.router`/`internal_router`、`shared_audit.router`、`shared_stores.router`、`shared_dictionaries.router`、`shared_files.router`/`internal_router`、`shared_events.router`，均以 `/api/v1/shared` 为主前缀）；保留原有商品域/dev_platform/agent 路由与异常处理器；`/healthz` 正常。
  - 验证：`TestClient` 遍历 `app.routes` 无冲突/重复路径；OpenAPI 不包含旧平台别名路径；所有 `/api/v1/shared` 目标路由存在。

- [ ] **T5.2 平台旧路径兼容别名**
  - 文件：`backend/app/shared/api/compat.py`（新建：`router` + `DeprecationMiddleware`）
  - 按 `plan.md` §4 实现：`DeprecationMiddleware` 命中 `/api/v1/platform/stores`、`/api/v1/platform/files`、`/api/v1/platform/files/*`、`/api/v1/platform/audit-logs` 时加 `Deprecation: true` 与 `Link: </api/v1/shared>; rel="successor-version"`；`compat.router` 的 `GET /stores` 用 `get_actor` + `apply_rls_context` + `list_stores`/`store_to_dict` + `page_result`，无旧写接口。
  - 验证：T5.3 别名测试通过；无越权/无新错误码；旧 `dev_platform` `/approvals` 路由不受影响。

- [ ] **T5.3 端到端验收测试**
  - 文件：`backend/tests/test_shared_acceptance.py`
  - 按 `plan.md` §5 编写 5 组验收：主旅程（store→bootstrap→dictionary→file presign/complete/scan/download→audit→code reserve→store disable→relay→contract/inbox）、权限/站点隔离、过渡别名+Deprecation/OpenAPI、统一信封/错误、验证命令辅助断言；使用 `reset_state`、`get_storage().put_bytes`、`relay_pending_outbox` fake publisher。
  - 验证：`cd backend && uv run pytest -q tests/test_shared_acceptance.py -q` 全绿；如失败定位并回修对应阶段（同步更新对应阶段 `tasks.md`/`plan.md` 记录的偏差）。

- [ ] **T5.4 全量回归与迁移验证**
  - 文件：无新增（运行验证；必要时修复测试/文档）
  - 执行并记录结果到 `../status.md`：
    - `cd backend && uv run pytest -q`（全部通过，记录通过数/告警）
    - `cd backend && uv run python -m compileall -q app tests alembic`
    - `cd backend && uv run pytest -q tests/test_infra.py -q`（Alembic SQLite `upgrade head`=`0005_shared_event_contracts_seed` / `downgrade base`；RLS SQL 源检查）
    - 如环境有 PostgreSQL 可选执行迁移/RLS（没有则注明未执行）
  - 验证：全部命令成功；若失败修复后重跑并记录。

- [ ] **T5.5 文档同步与状态更新**
  - 文件：`backend/README.md`、`backend/app/README.md`、`backend/app/shared/README.md`、`spec/domains/shared/README.md`、`spec/domains/shared/steps/README.md`（如需）、`spec/domains/shared/steps/status.md`、`README.md`（根目录索引）；必要时 `spec/domains/shared/data-model-design.md`/`api-design.md` 待确认项补实施决策
  - 同步：共享目录/路由/环境变量/依赖/队列/验证命令；限制清单（`plan.md` §6）；steps 状态表全部任务勾选/完成时间/验证输出摘要；`spec/domains/shared/README.md` 链接到 `steps/`；根 README spec 索引补 `shared/steps/`。
  - 验证：README 文件/目录说明与实际一致；所有新建目录有 README；`../status.md` 无未完成占位（除明确记录的后续项）。

## 接口契约（最终对外）

- 共享 API 主前缀：`/api/v1/shared`（公开/管理 + `/internal/*` 服务接口）。
- 过渡别名：`GET /api/v1/platform/stores`、`/api/v1/platform/files/*`、`GET /api/v1/platform/audit-logs`；响应带 `Deprecation: true`、`Link`。
- 环境变量：`SHARED_DB_SCHEMA`、`SHARED_STORAGE_DIR`、`SHARED_STORAGE_BUCKET`、`SHARED_INTERNAL_TOKEN`、`SHARED_EVENT_PUBLISH_URL`。
- 迁移 head：`0005_shared_event_contracts_seed`。
- Celery 任务/队列：`shared.outbox.relay` @ `shared.events`。
- 依赖：`python-multipart`、`jsonschema`。

## 完成定义

- 5 个任务全部勾选；
- `uv run pytest -q` 全绿、`compileall app tests alembic` 通过、Alembic 迁移验证通过（记录输出到 `../status.md`）；
- 兼容别名带 Deprecation 头且不在 OpenAPI；端到端验收测试通过；
- 文档/状态/限制清单同步完成；无遗留“待补”占位或未登记错误码。
