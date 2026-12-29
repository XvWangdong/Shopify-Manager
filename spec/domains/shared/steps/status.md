# 全域共享底座开发总进度

> 更新时间：2026-12-29（能力补齐）
> 当前状态：**已完成（含能力补齐）**（阶段 00–05 全部完成，42/42 任务；后端 `uv run pytest -q` = **87 passed, 2 skipped**；`compileall app tests alembic` 通过；SQLite Alembic `upgrade head`/`downgrade base` 通过，head=`0005_shared_event_contracts_seed`）
> 说明：每个阶段的详细任务见对应目录 `tasks.md`（已全部勾选）；本文件由执行者在每个阶段结束后更新（完成时间、测试结果、偏差/风险）。

## 阶段进度

| 阶段 | 文件夹 | 任务数 | 状态 | 进度 | 开始时间 | 完成时间 | 备注 |
|---|---|---|---:|---|---:|---|---|---|
| 00 | `00-foundation-models/` | 8 | 已完成 | 100% | 2026-12-29 | 2026-12-29 | `shared` 包/12 表/迁移 0003–0004/seed/测试夹具 |
| 01 | `01-shared-kernel/` | 8 | 已完成 | 100% | 2026-12-29 | 2026-12-29 | 权限/上下文/审计/幂等/编号/Outbox 写入/API |
| 02 | `02-sites-dictionaries/` | 7 | 已完成 | 100% | 2026-12-29 | 2026-12-29 | 站点、字典、ETag、bootstrap、审计/事件/幂等 |
| 03 | `03-files-storage/` | 6 | 已完成 | 100% | 2026-12-29 | 2026-12-29 | 本地存储适配、文件服务/API/内部关联与扫描 |
| 04 | `04-events-outbox-ops/` | 8 | 已完成 | 100% | 2026-12-29 | 2026-12-29 | 契约/校验/Inbox/Relay/Celery/运维 API/契约 seed（0005） |
| 05 | `05-integration-acceptance/` | 5 | 已完成 | 100% | 2026-12-29 | 2026-12-29 | 路由集成、旧路径兼容别名、验收测试、全量回归与文档 |

## 任务进度明细

> 与各阶段 `tasks.md` 一一对应（均为已完成）。

### 00-foundation-models（8 项）

| 任务 | 状态 | 备注 |
|---|---|---|
| T0.1 工程骨架与配置 | 已完成 | `app/shared` 包、`config.shared_db_schema` 等配置 |
| T0.2 SharedBase 与 12 张 ORM 表 | 已完成 | `app/shared/models.py` |
| T0.3 种子数据模块 | 已完成 | 6 字典类型 + 最小项集 + 7 编号定义 + 初始计数行 |
| T0.4 数据库初始化与测试夹具集成 | 已完成 | `app/database.py` 同时建/删商品域与共享表；conftest 临时目录 |
| T0.5 基线迁移 0003（建表 + seed） | 已完成 | `0003_shared_baseline.py` |
| T0.6 PostgreSQL RLS 迁移 0004 | 已完成 | `0004_shared_rls.py`（6 张表策略，SQLite 跳过） |
| T0.7 基础测试与 Alembic 回归 | 已完成 | `test_shared_foundation.py`、`test_infra.py` |
| T0.8 文档与编译验证 | 已完成 | README + compileall + 全量测试通过 |

### 01-shared-kernel（8 项）

| 任务 | 状态 | 备注 |
|---|---|---|
| T1.1 权限扩展与共享上下文/RLS 辅助 | 已完成 | `auth.py` 新增 `platform:admin/file/audit_read`；`shared/context.py` |
| T1.2 审计服务 | 已完成 | `services/audit.py`（脱敏/拒绝审计/查询） |
| T1.3 幂等服务 | 已完成 | `services/idempotency.py` |
| T1.4 Outbox 写入原语 | 已完成 | `services/outbox.py`（阶段 04 接入契约校验） |
| T1.5 编号序列服务 | 已完成 | `services/codes.py`（含初始计数配置/分段/模板） |
| T1.6 编号/审计 API 与内部服务鉴权 | 已完成 | `api/codes.py`、`api/audit.py`、`schemas.py`、`main.py` |
| T1.7 内核测试 | 已完成 | `test_shared_kernel.py`（5 项） |
| T1.8 文档与编译验证 | 已完成 | README 同步；compileall/全量测试通过 |

### 02-sites-dictionaries（7 项）

| 任务 | 状态 | 备注 |
|---|---|---|
| T2.1 站点服务 | 已完成 | `services/stores.py`（CRUD/状态动作/bootstrap/事件/审计） |
| T2.2 字典服务与 ETag | 已完成 | `services/dictionaries.py`（revision/ETag/事件/审计） |
| T2.3 启动与站点 API 及公共幂等辅助 | 已完成 | `api/common.py`、`api/stores.py` |
| T2.4 字典 API | 已完成 | `api/dictionaries.py`（ETag/304/管理写） |
| T2.5 路由挂载与事件/审计/幂等接线 | 已完成 | `main.py` |
| T2.6 站点/字典测试 | 已完成 | `test_shared_stores_dicts.py`（4 项） |
| T2.7 文档与编译验证 | 已完成 | README 同步；compileall/全量测试通过 |

### 03-files-storage（6 项）

| 任务 | 状态 | 备注 |
|---|---|---|
| T3.1 存储适配器与配置 | 已完成 | `adapters/storage.py`（LocalStorageBackend）、`SHARED_STORAGE_*` |
| T3.2 文件服务（状态机/权限/元数据） | 已完成 | `services/files.py`（预签名/完成/直传/扫描/下载/删除/关联） |
| T3.3 文件公共 API | 已完成 | `api/files.py` 公共路由、`python-multipart` 依赖、`main.py` |
| T3.4 文件内部 API（link/unlink/scan-result） | 已完成 | `api/files.py` `internal_router` |
| T3.5 文件测试 | 已完成 | `test_shared_files.py`（6 项） |
| T3.6 文档与编译验证 | 已完成 | README 同步；compileall/全量测试通过 |

### 04-events-outbox-ops（8 项）

| 任务 | 状态 | 备注 |
|---|---|---|
| T4.1 事件契约服务与依赖 | 已完成 | `services/contracts.py` + `jsonschema` 依赖 |
| T4.2 Outbox 校验与序列化扩展 | 已完成 | `outbox.py` 接入 `validate_event_payload`、`event_to_envelope` |
| T4.3 Inbox 消费服务 | 已完成 | `services/inbox.py` |
| T4.4 Relay Worker 与 Celery 任务 | 已完成 | `shared/workers/relay.py`、`shared.outbox.relay`@`shared.events` |
| T4.5 事件契约/Outbox/Inbox API | 已完成 | `api/events.py`、`main.py` |
| T4.6 共享事件契约 seed 与迁移 0005 | 已完成 | `seed.py` 5 条 active 契约、`0005_shared_event_contracts_seed.py`、`test_infra.py` |
| T4.7 事件测试 | 已完成 | `test_shared_events.py`（5 项） |
| T4.8 文档与编译验证 | 已完成 | README 同步；compileall/全量测试通过 |

### 05-integration-acceptance（5 项）

| 任务 | 状态 | 备注 |
|---|---|---|
| T5.1 启动与路由收尾检查 | 已完成 | `main.py` 全部共享路由/旧路径别名/中间件 |
| T5.2 平台旧路径兼容别名 | 已完成 | `api/compat.py`（`GET /api/v1/platform/stores`、`DeprecationMiddleware`） |
| T5.3 端到端验收测试 | 已完成 | `test_shared_acceptance.py`（4 项） |
| T5.4 全量回归与迁移验证 | 已完成 | 81 passed；compileall 通过；SQLite Alembic head/downgrade 通过 |
| T5.5 文档同步与状态更新 | 已完成 | backend/root/shared 文档与 steps 状态同步 |

## 总体验收记录

| 检查项 | 状态 | 记录 |
|---|---|---|
| `cd backend && uv run pytest -q` | 通过 | **87 passed, 2 skipped**（产品域 54 + 共享底座 33；跳过的 2 项为需 `SHARED_PG_TEST_URL` 的 PG 集成测试） |
| `cd backend && uv run python -m compileall -q app tests alembic` | 通过 | `compileall=OK` |
| Alembic `upgrade head` / `downgrade base`（SQLite） | 通过 | `tests/test_infra.py` 覆盖；head=`0005_shared_event_contracts_seed`；6 字典类型 + 5 active 共享契约 |
| 商品域现有测试无回归 | 通过 | 原有 54 项产品域测试全部通过 |
| 阶段 05 端到端验收 | 通过 | `test_shared_acceptance.py`：主旅程、权限/隔离、旧路径别名、统一信封 |

## 实现记录 / 与计划的偏差

1. **编号初始值**：为匹配设计示例（`C-1001`/`DD-2001`/`SPU-1001`/`SO-8821`/`PO-102`/`AP-01`），`seed.py` 为 `scope_policy='none'` 的 6 条序列额外 seed 初始计数行（`next_value` 见 `00-foundation-models/plan.md` §4.3）；`crawl_task`（daily）按日从 1 开始。
2. **审计表分区**：`shared.audit_log` 初始为普通表 + 索引（未建 PostgreSQL 月分区），与计划阶段 00/05 的限制一致。
3. **字典缓存**：使用确定性 revision + `ETag`/`If-None-Match` 304；未接 Redis 缓存；`shared.dictionary.updated` 事件已写入 Outbox 供后续缓存失效。
4. **文件存储**：仅实现 `LocalStorageBackend`（`local://` URL、metadata sidecar）；真实 S3/R2/MinIO、CDN、病毒扫描器未接；扫描结果通过内部接口回写。
5. **事件 Relay**：默认 publisher 为本地 no-op 或 `SHARED_EVENT_PUBLISH_URL` HTTP 适配；未接真实 RabbitMQ；Celery 任务 `shared.outbox.relay` 已注册到 `shared.events` 队列；PG 并发领取仅使用 `FOR UPDATE SKIP LOCKED` 条件分支，未在 PG 实库压测。
6. **内部服务鉴权**：`X-Service-Name` 必填 + 可选 `SHARED_INTERNAL_TOKEN` 校验（开发态 `DEV_AUTH=true` 且未配置 token 时可仅凭服务名）；未实现 mTLS/服务签名。
7. **PostgreSQL RLS**：`0004_shared_rls.py` 提供策略 SQL 并通过源检查；未在真实 PostgreSQL 实跑；数据库角色/GRANT（`app_domain`/`shared_worker`/`analytics_ro`/BYPASSRLS）不在 Alembic 迁移中，需部署脚本/DBA 配置。
8. **权限/下载粒度**：文件下载授权按 `platform:file/admin`、上传人、关联域读权限（`<domain>:read`）+ 站点范围；未实现域实体级授权回调；`is_shared=true` 文件仅 `platform:file`/`platform:admin` 可下载。
9. **兼容别名**：`/api/v1/platform/stores`（仅 GET）、`/api/v1/platform/files/*`、`/api/v1/platform/audit-logs` 保留为过渡别名（`include_in_schema=False`，响应带 `Deprecation: true` 与 `Link`），后续版本下线；平台域真实实现落地时应移除。
10. **未实现/后置**：保留清理任务（Outbox/Inbox/审计分区归档、幂等过期清理、待上传/已删除文件对象物理清理）；审计查询本身不写审计；`SHARED_FILE_LINK_DUPLICATE` 保留未使用（重复关联幂等返回既有）；未改造商品域/其他业务域使用 shared Outbox/审计/编号/文件；前端未接入 `/api/v1/shared`；真实 Keycloak 未接入（仍为开发 Header 鉴权）。
11. **新增依赖**：`python-multipart`（multipart 直传）、`jsonschema`（事件 payload 校验），已写入 `backend/pyproject.toml` 并同步 `backend/uv.lock`。

## 能力补齐记录（2026-12-29）

| 能力 | 状态 | 说明 |
|---|---|---|
| 保留清理服务 | 已完成 | `app/shared/services/retention.py`：`cleanup_retention` 清理过期已发布 Outbox（默认 14 天）、死信 Outbox（90 天）、已处理/跳过的 Inbox（60 天）、死信 Inbox（90 天）、过期幂等记录、过期 `pending_upload` 文件（转 `deleted` 并删对象）、已删除超期文件对象（默认 7 天）；写入 `shared.retention.cleanup` 审计 |
| 清理定时任务与调度 | 已完成 | Celery `shared.retention.cleanup`（队列 `shared.maintenance`）；Beat 每日 03:00 调度；同时注册 `shared.outbox.relay` 每 30 秒调度 |
| S3 兼容对象存储 | 已完成 | `S3StorageBackend`（boto3 预签名，兼容 AWS S3 / R2 / MinIO）；`SHARED_STORAGE_PROVIDER` 切换，`SHARED_STORAGE_*` 配置端点/凭证/path-style；假客户端单测覆盖 |
| RabbitMQ/Kombu 事件发布 | 已完成 | `app/shared/adapters/broker.py`：topic exchange 发布，默认 routing key 为事件 `event_type`；`publish_event_default` 优先 broker → HTTP → 本地 no-op；Kombu memory transport 单测覆盖 |
| PostgreSQL RLS / 并发 Relay 集成测试 | 已完成（默认跳过） | `tests/test_shared_pg_integration.py`：设置 `SHARED_PG_TEST_URL` 后验证 store 站点范围 RLS、Outbox producer 隔离、双线程并发 Relay 不重复领取/发布（需可创建 schema/role 的 PG 实例） |
| 新增依赖 | 已完成 | `boto3`（S3 兼容对象存储），已写入 `backend/pyproject.toml` 并同步 `backend/uv.lock` |

## 已知限制 / 后续待办

- PostgreSQL 真实环境集成测试需提供 `SHARED_PG_TEST_URL`（本地无 PG/Docker，默认跳过）；数据库角色/GRANT 仍需部署脚本配置。
- 外部扫描器、Keycloak 真实认证、mTLS/服务签名；S3/R2/MinIO 与 RabbitMQ 真实环境联调（适配器与单测已落地，需提供凭证/地址）。
- `shared.audit_log` PostgreSQL 月分区与归档任务；字典 Redis 缓存。
- 各业务域（product 等）迁移到共享底座（Outbox/审计/编号/文件）与旧路径别名下线。
- 前端接入 `/api/v1/shared`（启动数据/全局上传/平台管理页）。

## 更新记录

- 2026-12-28：创建 steps 目录、6 个阶段文件夹、42 个任务清单、总进度文件（全部未开始）。
- 2026-12-29：完成阶段 00–05 实现与测试；全量 `uv run pytest -q` = **81 passed**；`compileall app tests alembic` 通过；Alembic SQLite `upgrade head`/`downgrade base` 通过；文档/README/任务勾选与状态同步完成。
- 2026-12-29：能力补齐：保留清理服务 + Celery Beat、S3 兼容存储适配器（boto3）、RabbitMQ/Kombu 事件发布适配器、PostgreSQL RLS/并发 Relay 可选集成测试；`uv run pytest -q` = **87 passed, 2 skipped**；文档/配置示例同步完成。
