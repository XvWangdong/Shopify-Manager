# steps/04-events-outbox-ops

本文件夹为全域共享底座开发步骤 04（事件契约、Outbox 校验/Relay、Inbox 消费、事件运维 API 与共享事件契约种子）的计划与任务。当前状态：**已完成（100%）**。

## 文件

- `README.md`：本步骤说明
- `plan.md`：本步骤子计划
- `tasks.md`：本步骤任务清单（T4.1–T4.8）

## 范围

- 事件契约服务：JSON Schema 校验、契约 CRUD/状态动作（activate/deprecate/retire）
- Outbox 扩展：`emit_event` 接入契约校验（若存在 active 契约）；`event_to_envelope`/`outbox_to_dict` 完整化
- Relay：`relay_pending_outbox` 领取/发布/失败退避/死信/租约回收；可注入 publisher（默认本地/HTTP 适配）；Celery 任务 `shared.outbox.relay`（队列 `shared.events`）
- Inbox：`consume_once` 消费幂等（`(consumer, event_id)`）、失败重试、`mark_inbox_dead`、`inbox_to_dict`
- 事件管理 API：`/events/contracts*`、`/events/outbox*`、`/events/inbox*`
- 共享事件契约 seed（迁移 `0005_shared_event_contracts_seed`）
- 测试 `test_shared_events.py`、更新 `test_infra.py`（head 改 `0005`）

## 依赖

- 步骤 00（表）、01（Outbox `emit_event`/审计/幂等/内部鉴权/上下文）、02（`api/common.py`、`shared.store.status_changed`/`shared.dictionary.updated` 事件）、03（`shared.file.*` 事件）
- 新增 Python 依赖：`jsonschema`（校验事件 payload；T4.1 加入 `backend/pyproject.toml`）

## 不包含

- 真实 RabbitMQ 客户端/生产者接入（默认本地/HTTP publisher 适配器；真实 broker 后续任务）
- 真实 DLQ 管理 UI、事件重放管理页
- 业务域事件契约全量补录（仅 seed 5 个 `shared.*` 事件；业务事件注册走 API/后续域计划）

## 参考

- 上级说明：`../README.md`、`../status.md`
- 数据模型：`../../data-model-design.md` §3.6、§4、§6
- API：`../../api-design.md` §3.5、§4.6、§5、§6、§7、§8、§9
- 事件信封/跨域约定：`../../../../api-conventions.md` §3.1、§3.2
- 阶段 01/02/03 契约：`../01-shared-kernel/tasks.md`、`../02-sites-dictionaries/tasks.md`、`../03-files-storage/tasks.md`
