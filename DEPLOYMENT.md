# 部署与 CI/CD（GitHub Actions → WSL Docker）

本文说明如何把本仓库从 GitHub 自动构建、测试并部署到 **WSL 中的 Docker**。

整体链路：

```text
GitHub push(main) / workflow_dispatch
        │
        ▼
.github/workflows/ci-cd.yml
  ├─ backend-test（uv sync / compileall / pytest）
  ├─ frontend-test（npm ci / typecheck / test / build）
  ├─ docker-build-push（构建 backend/frontend 镜像 → 推送 GHCR）
  └─ deploy（在 WSL self-hosted runner 上 docker compose pull/up + 健康检查）
        │
        ▼
WSL Docker Compose 栈：
  postgres（PostgreSQL 16）
  rabbitmq（RabbitMQ 3.13 + management）
  backend（FastAPI，启动时自动 alembic upgrade head）
  worker（Celery worker）
  beat（Celery beat：共享 Outbox Relay / 保留清理调度）
  frontend（Nginx 静态站点 + /api 与 /healthz 反向代理到 backend）
```

## 1. 仓库文件

| 文件 | 作用 |
|---|---|
| `docker-compose.yml` | 生产/部署编排：PostgreSQL、RabbitMQ、backend、worker、beat、frontend |
| `.env.prod.example` | 部署环境变量示例（复制为 `.env` 后修改；不要提交真实密钥） |
| `backend/Dockerfile` | 后端镜像（Python 3.12 + uv + 依赖），默认启动 `uvicorn` |
| `backend/docker-entrypoint.sh` | 启动入口：默认先执行 `alembic upgrade head`，再执行容器命令 |
| `backend/.dockerignore` | 后端镜像构建忽略文件 |
| `frontend/Dockerfile` | 前端多阶段构建（Node 22 构建 → Nginx 1.27 托管） |
| `frontend/nginx.conf` | SPA 回退、`/api/` 与 `/healthz` 代理到 `backend:8000`（SSE 关闭缓冲） |
| `frontend/.dockerignore` | 前端镜像构建忽略文件 |
| `.github/workflows/ci-cd.yml` | GitHub Actions CI/CD 工作流 |
| `.gitignore` | 忽略 `.env`、构建产物、日志、本地数据库等 |

## 2. WSL 前置准备

以下命令在 **WSL（Ubuntu 为例）** 中执行：

```bash
# 1) 安装 Docker Engine + Compose 插件（若已安装可跳过）
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker "$USER"
# 退出并重新打开 WSL 终端，或执行 newgrp docker

# 2) 验证
docker --version
docker compose version
docker ps
```

> WSL 中 Docker 需要处于运行状态（Docker Desktop 的 WSL Integration，或 WSL 内 systemd 启动 dockerd）。  
> 同时建议确认 WSL 可以访问 `ghcr.io`（首次 `docker pull` 如需登录，工作流会自动 `docker login`）。

## 3. 安装 GitHub Actions self-hosted runner（WSL）

工作流 `deploy` job 使用标签 `self-hosted, Linux, wsl` 在 WSL 中执行（`self-hosted`、`Linux`、`X64` 为 runner 默认标签，额外添加自定义标签 `wsl` 即可）。

1. 打开 GitHub 仓库 → **Settings → Actions → Runners → New self-hosted runner**，选择 Linux x64，复制页面上的下载与配置命令。
2. 在 WSL 中执行（示例，runner 版本与 token 以 GitHub 页面为准）：

```bash
mkdir -p ~/actions-runner && cd ~/actions-runner
# 按 GitHub 页面命令下载并解压 actions-runner-linux-x64-<version>.tar.gz
./config.sh \
  --url https://github.com/<owner>/Shopify-Manager \
  --token <RUNNER_TOKEN> \
  --name wsl-docker \
  --work _work \
  --labels wsl
./run.sh   # 前台验证能连上 GitHub
```

3. 验证成功后安装为服务并启动：

```bash
sudo ./svc.sh install "$USER"
sudo ./svc.sh start
sudo ./svc.sh status
```

4. 确认 runner 用户有 Docker 权限：执行 `docker ps` 不报 permission denied；若报错，确认已加入 `docker` 组并重启 runner 服务。
5. 在 GitHub 仓库 **Settings → Actions → Runners** 中应看到 `wsl-docker` 状态为 Idle，标签含 `self-hosted`、`linux`、`wsl`。

## 4. 配置 GitHub Secrets 与 Variables

进入仓库 **Settings → Secrets and variables → Actions**：

### Secrets（敏感，必需/可选）

| Secret | 说明 | 默认值 |
|---|---|---|
| `POSTGRES_PASSWORD` | PostgreSQL 密码（建议强随机） | `shopify` |
| `RABBITMQ_DEFAULT_PASS` | RabbitMQ 密码（建议强随机） | `shopify` |
| `SHARED_INTERNAL_TOKEN` | 共享底座内部服务令牌（非开发环境必须配置强随机） | `change-me-internal-token` |
| `SHARED_STORAGE_ACCESS_KEY` / `SHARED_STORAGE_SECRET_KEY` | S3/R2/MinIO 凭证（使用 S3 存储时） | 空 |
| `MCP_SELLERSPRITE_SECRET_KEY` / `MCP_META_ADS_TOKEN` / `MCP_FIRECRAWL_API_KEY` / `MCP_KEEPA_API_KEY` / `MCP_APIFY_TOKEN` / `MCP_SERVERS_JSON` | MCP 密钥（可选） | 空 |

### Variables（非敏感，可选）

| Variable | 说明 | 默认值 |
|---|---|---|
| `FRONTEND_PORT` | 对外暴露端口（WSL/Windows localhost） | `8080` |
| `BIND_HOST` | 监听地址；`127.0.0.1` 仅本机，`0.0.0.0` 允许局域网 | `127.0.0.1` |
| `POSTGRES_USER` / `POSTGRES_DB` | PostgreSQL 用户/库名 | `shopify` / `shopify_manager` |
| `PRODUCT_DB_SCHEMA` / `SHARED_DB_SCHEMA` | PostgreSQL schema | `product` / `shared` |
| `RABBITMQ_DEFAULT_USER` | RabbitMQ 用户 | `shopify` |
| `APP_ENV` / `DEV_AUTH` / `LLM_STUB` | 应用运行环境/鉴权/stub 开关 | `production` / `false` / `true` |
| `SHARED_STORAGE_PROVIDER` / `SHARED_STORAGE_BUCKET` | 存储提供方与桶名 | `local` / `shared` |
| `SHARED_STORAGE_REGION` / `SHARED_STORAGE_ENDPOINT_URL` / `SHARED_STORAGE_FORCE_PATH_STYLE` | S3 兼容存储配置 | 空 / 空 / `false` |

## 5. 触发与使用

- **CI**：向 `main` 分支 push 或创建 PR 时，自动运行后端与前端测试。
- **构建与部署**：`main` 分支 push（测试通过后）自动构建镜像并推送到 GHCR：
  - `ghcr.io/<owner>/shopify-manager-backend:<commit-sha>` 与 `:latest`
  - `ghcr.io/<owner>/shopify-manager-frontend:<commit-sha>` 与 `:latest`
  随后在 WSL runner 上执行 `docker compose pull` / `docker compose up -d --remove-orphans`，并轮询 `/healthz`。
- **手动部署/回滚**：GitHub Actions 页面选择 `CI/CD` → **Run workflow**：
  - `image_tag` 留空：重新构建并部署当前 commit；
  - 填写已有 tag（如历史 commit sha）：仅拉取并部署该镜像。
- 部署后访问：`http://127.0.0.1:8080`（或 `http://<WSL IP>:<FRONTEND_PORT>`，取决于 `BIND_HOST`）。

## 6. 本地 WSL 手动 Compose 部署（可选）

不通过 GitHub Actions 时，可在 WSL 仓库目录执行：

```bash
cp .env.prod.example .env
# 编辑 .env：至少修改 POSTGRES_PASSWORD、RABBITMQ_DEFAULT_PASS、SHARED_INTERNAL_TOKEN
docker compose up -d --build
docker compose ps
curl -fsS http://127.0.0.1:8080/healthz
```

常用运维命令：

```bash
docker compose logs -f backend worker beat frontend
docker compose restart backend worker
docker compose down            # 停止（保留数据卷）
docker compose down -v         # 停止并删除数据卷（慎用）
docker compose exec backend alembic current
docker compose exec backend alembic upgrade head
```

## 7. 注意事项与当前限制

- **鉴权**：当前应用仍使用开发 Header 鉴权（默认管理员）；`DEV_AUTH=false` 仅强制内部服务 `SHARED_INTERNAL_TOKEN`。在公网暴露前请接入 Keycloak/反向代理认证，并保持 `BIND_HOST=127.0.0.1` 或加防火墙。
- **数据库密码**：`DATABASE_URL` 由 `docker-compose.yml` 拼接，`POSTGRES_PASSWORD` 请使用不含 `@ : / ? #` 的 URL 安全字符（或自行编码），避免连接串解析失败。
- **迁移**：`backend` 容器默认 `RUN_MIGRATIONS=true`，启动时执行 `alembic upgrade head`；`worker`/`beat` 设置 `RUN_MIGRATIONS=false`，并依赖 backend 健康后启动。
- **健康检查**：Compose 健康检查访问 `/healthz`（Nginx 代理到 backend），部署工作流轮询 `http://127.0.0.1:<FRONTEND_PORT>/healthz`。
- **存储卷**：PostgreSQL 数据在 `shopify-manager_postgres_data`，共享底座本地文件在 `shopify-manager_shared_storage`，RabbitMQ 数据在 `shopify-manager_rabbitmq_data`。
- **GHCR 私有镜像**：工作流在部署 job 中通过 `GITHUB_TOKEN` 登录 GHCR 后拉取；若手动在 WSL 拉取私有镜像，需先 `docker login ghcr.io`。
- **Runner 标签**：若修改 runner 标签，请同步修改 `.github/workflows/ci-cd.yml` 中 `deploy.runs-on`（当前为 `self-hosted, Linux, wsl`；runner 默认已有 `self-hosted/Linux/X64`，只需额外加 `wsl`）。
- **仓库当前尚未跟踪的共享底座/前端新文件**：提交到 GitHub 前需先 `git add` 并提交这些目录（`backend/app/shared/`、`backend/tests/test_shared_*.py`、`backend/alembic/versions/0003–0005*.py`、`frontend/src/api/`、`frontend/src/pages/product/`、`frontend/src/test/product.test.tsx`），否则 CI 构建镜像会缺少代码。
