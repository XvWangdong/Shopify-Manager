# steps/01-shared-kernel

本文件夹为全域共享底座开发步骤 01（共享内核：权限上下文、审计、幂等、编号、Outbox 写入原语与相关 API）的计划与任务。当前状态：**已完成（100%）**。

## 文件

- `README.md`：本步骤说明
- `plan.md`：本步骤子计划
- `tasks.md`：本步骤任务清单（T1.1–T1.8）

## 范围

- 权限扩展（`platform:admin`、`platform:file`、`platform:audit_read`）与共享上下文/内部服务鉴权依赖
- RLS 会话上下文写入辅助 `apply_rls_context`
- 审计写入/拒绝审计/查询服务与 `GET /api/v1/shared/audit-logs`；内部服务审计追加 `POST /api/v1/shared/internal/audit-logs`
- 幂等记录服务（`Idempotency-Key` 的 begin/complete/fail、指纹、重放/冲突/进行中/租约回收）
- 编号序列定义/分段/并发分配服务与 `GET /api/v1/shared/codes/sequences*`、`POST /api/v1/shared/internal/codes/reserve`
- Outbox 写入原语 `emit_event`（不实现 Relay/契约校验，留待步骤 04）
- 内核单元/接口测试

## 依赖

- 步骤 00 已完成（`SharedBase` 模型、seed、迁移、初始化集成）

## 参考

- 上级说明：`../README.md`、`../status.md`
- 共享底座数据模型：`../../data-model-design.md` §3.3、§3.5、§3.6（Outbox 写入）、§3.7
- 共享底座 API：`../../api-design.md` §2、§4.4、§4.5、§4.6（Outbox 读取留待 04）、§5、§8、§9
- 全局约定：`../../../../api-conventions.md` §2（信封/幂等/站点隔离/错误码）
