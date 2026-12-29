# backend/app/shared/adapters

共享底座外部依赖适配器。

## 文件

- `README.md`：本目录说明
- `__init__.py`：包标识
- `storage.py`：对象存储抽象 `StorageBackend`、本地文件系统实现 `LocalStorageBackend`、S3 兼容实现 `S3StorageBackend`（AWS S3 / Cloudflare R2 / MinIO，基于 boto3 预签名）；`get_storage()` 按 `SHARED_STORAGE_PROVIDER` 返回单例，`create_s3_client()` 构建客户端，`reset_storage()` 重置单例。
- `broker.py`：RabbitMQ/Kombu 事件发布适配器（`publish_event_broker`，topic exchange、默认以事件 `event_type` 为 routing key）。
