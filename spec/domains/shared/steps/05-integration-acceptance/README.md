# steps/05-integration-acceptance

本文件夹为全域共享底座开发步骤 05（前端兼容别名、全量集成、端到端验收与文档同步）的计划与任务。当前状态：**已完成（100%）**。

## 文件

- `README.md`：本步骤说明
- `plan.md`：本步骤子计划
- `tasks.md`：本步骤任务清单（T5.1–T5.5）

## 范围

- `app/main.py` 收尾检查：全部 shared 路由（公共/内部）、兼容别名、中间件顺序、`init_db()`
- 平台旧路径过渡别名：`/api/v1/platform/stores`（仅 GET）、`/api/v1/platform/files/*`、`/api/v1/platform/audit-logs` + `Deprecation: true` 响应头
- 端到端验收测试 `test_shared_acceptance.py`（bootstrap→站点/字典→文件→编号→审计→事件→Relay→Inbox→兼容别名）
- 全量回归：`uv run pytest -q`、`compileall app tests alembic`、SQLite Alembic `upgrade head`/`downgrade base`
- 文档同步：`backend/README.md`、`backend/app/README.md`、shared README/steps README/status、`spec/domains/shared/README.md`、根 README 的项目索引（如适用）；记录实现偏差与后续项

## 依赖

- 步骤 00–04 全部完成且各自验收通过

## 不包含

- 真实 Keycloak/S3/RabbitMQ/PostgreSQL 集成测试与部署
- 商品域/其他业务域切换到共享底座（后续独立计划）
- 前端接入 `/api/v1/shared`
- 审计月分区、保留清理定时任务实现（记录为后续）

## 参考

- 上级说明：`../README.md`、`../status.md`
- 共享底座设计：`../../README.md`、`../../data-model-design.md`、`../../api-design.md`
- 阶段 00–04 计划/任务：`../00-foundation-models/` ~ `../04-events-outbox-ops/`
- 现有应用入口：`backend/app/main.py`、`backend/app/workers/celery_app.py`、`backend/alembic/versions/`
