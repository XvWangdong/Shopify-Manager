# steps/03-files-storage

本文件夹为全域共享底座开发步骤 03（文件对象、对象存储适配器、上传/下载/删除与内部关联/扫描接口）的计划与任务。当前状态：**已完成（100%）**。

## 文件

- `README.md`：本步骤说明
- `plan.md`：本步骤子计划
- `tasks.md`：本步骤任务清单（T3.1–T3.6）

## 范围

- `StorageBackend` 抽象 + 本地文件系统实现（`LocalStorageBackend`）与配置（`SHARED_STORAGE_DIR`、`SHARED_STORAGE_BUCKET`）
- 文件服务：预签名、完成上传（HEAD 校验/移动/sha256）、multipart 小文件直传、元数据/下载授权、软删、文件关联/取消关联、扫描结果回写
- 文件状态机：`pending_upload → pending_scan → available | quarantined → deleted`；下载授权与审计
- API：`POST /api/v1/shared/files/presign`、`POST /files/complete`、`POST /files`、`GET /files/{id}`、`POST /files/{id}/actions/delete`；内部 `POST /internal/files/{file_id}/links`、`DELETE /internal/files/{file_id}/links/{link_id}`、`POST /internal/files/{file_id}/scan-result`
- 事件写入：`shared.file.ready`、`shared.file.quarantined`、`shared.file.deleted`
- 测试 `test_shared_files.py`

## 依赖

- 步骤 00（表）、01（上下文/审计/幂等/Outbox `emit_event`）、02（`api/common.py` 幂等辅助）
- 本阶段不依赖步骤 04（Relay/契约校验）；事件只写 pending Outbox

## 不包含

- 真实 S3/R2/MinIO SDK、CDN、病毒扫描器（本地适配器 + 内部扫描回调模拟）
- 文件物理清理任务、保留策略调度
- 前端上传组件改造

## 参考

- 上级说明：`../README.md`、`../status.md`
- 数据模型：`../../data-model-design.md` §3.4、§5、§6
- API：`../../api-design.md` §2、§3.3、§4.3、§5、§6.3、§7、§8、§9
- 阶段 01/02 契约：`../01-shared-kernel/tasks.md`、`../02-sites-dictionaries/tasks.md`
