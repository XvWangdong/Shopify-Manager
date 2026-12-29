# steps/02-sites-dictionaries

本文件夹为全域共享底座开发步骤 02（站点主数据、字典参考数据、启动数据与对应 API）的计划与任务。当前状态：**已完成（100%）**。

## 文件

- `README.md`：本步骤说明
- `plan.md`：本步骤子计划
- `tasks.md`：本步骤任务清单（T2.1–T2.7）

## 范围

- 站点服务：列表/详情/新建/编辑/状态动作（disable/enable/archive），站点范围裁剪、乐观锁、审计、`shared.store.status_changed` 事件
- 字典服务：类型/项列表、ETag/revision、创建类型/项、编辑项（code 不可变）、审计、`shared.dictionary.updated` 事件
- API：`GET /api/v1/shared/bootstrap`、`/stores*`、`/dictionaries*`
- 写接口接入 `Idempotency-Key`（`api/common.py` 公共幂等辅助）
- 测试 `test_shared_stores_dicts.py`

## 依赖

- 步骤 00（模型/seed/迁移）
- 步骤 01（权限/上下文、审计、幂等、Outbox `emit_event`、`require_idempotency_key`）

## 不包含

- 字典 Redis 缓存（使用确定性 ETag + 客户端缓存实现，见 `plan.md` 风险）
- 文件/事件契约/Relay/兼容别名（阶段 03–05）

## 参考

- 上级说明：`../README.md`、`../status.md`
- 数据模型：`../../data-model-design.md` §3.1、§3.2
- API：`../../api-design.md` §2、§3.1/§3.2/§3.6、§4.1、§4.2、§5、§6.3、§9
- 阶段 01 契约：`../01-shared-kernel/tasks.md`「接口契约」
