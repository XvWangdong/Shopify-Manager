# backend/tests

后端自动化测试目录，使用 `pytest` 与 FastAPI `TestClient`，共 19 个测试文件、93 个通过用例（产品域 + 共享底座 + Agent/基础设施；另有 2 个 PostgreSQL 集成用例默认跳过，设置 `SHARED_PG_TEST_URL` 后运行）。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识 `tests` 为 Python 包
- `conftest.py`：在导入应用前设置临时 SQLite `DATABASE_URL`、临时 `SHARED_STORAGE_DIR`，清理 `PRODUCT_DB_SCHEMA`/`SHARED_DB_SCHEMA`；提供每个用例自动重置数据库（含 shared 表与 seed）、`platform_stub.reset()`、`agent_runtime_stub.reset()`，以及 `TestClient`、管理员/其他站点/Agent Header 和 `admin_actor` fixture
- `test_calc.py`：`services/calc.py` 中 `calculate_dd` 的单元测试
- `test_product_flow.py`：产品域 F1–F5 全链路测试
- `test_crawl_single_url.py`：单链接抓取适配器测试（URL 规范化/去重键、JSON-LD 解析、反爬/JS 空页面报错）
- `test_agent.py`：Agent 工具网关测试
- `test_langgraph.py`：LangGraph 主图/子图、检查点与 interrupt/resume 测试
- `test_agent_api.py`：`/api/v1/agent` 接口测试（含 SSE 事件帧 id 与 `Last-Event-ID`/`last_event_id` 补发过滤）
- `test_mcp.py`：MCP 客户端/配置/工具测试
- `test_infra.py`：基础设施测试（Alembic 迁移 head=`0006_widen_product_columns`、字段长度校验、共享/产品 RLS 策略 SQL、检查点工厂）
- `test_outbox_celery.py`：产品域 Outbox 与 Celery 测试
- `test_shared_foundation.py`：共享底座 12 张表/约束、`init_db`/`reset_db`、seed 幂等
- `test_shared_kernel.py`：权限/内部鉴权/拒绝审计、审计查询、幂等生命周期、编号序列、Outbox 写入
- `test_shared_stores_dicts.py`：站点 CRUD/状态动作/事件、bootstrap、字典/ETag/304、权限隔离
- `test_shared_files.py`：本地存储适配、预签名/完成/直传、扫描/下载/删除、授权隔离、文件关联
- `test_shared_events.py`：事件契约生命周期/校验、Relay 退避/死信/重试、Inbox 消费、事件运维 API、Celery 任务
- `test_shared_acceptance.py`：共享底座端到端验收、权限/站点隔离、`/api/v1/platform/*` 过渡别名与统一信封
- `test_shared_retention.py`：保留清理（Outbox/Inbox/幂等/文件对象）与 Celery Beat 任务调度
- `test_shared_storage_s3.py`：S3 兼容存储适配器（假客户端注入）预签名/读写/移动/删除与 key 校验
- `test_shared_broker.py`：RabbitMQ/Kombu 事件发布与 `publish_event_default` 适配器选择（Kombu memory transport）
- `test_shared_pg_integration.py`：PostgreSQL RLS 策略与并发 Relay 集成测试（默认跳过，需 `SHARED_PG_TEST_URL`）

## 运行方式

```powershell
cd backend
uv run pytest -q
```
