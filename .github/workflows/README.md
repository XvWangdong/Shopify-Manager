# .github/workflows

GitHub Actions 工作流定义目录。

## 文件

- `README.md`：本目录说明
- `ci-cd.yml`：
  - `backend-test`：Ubuntu + Python 3.12 + uv，执行 `compileall` 与 `pytest`（SQLite，PG 可选用例跳过）。
  - `frontend-test`：Ubuntu + Node 22，执行 `npm ci`、`typecheck`、`test`、`build`。
  - `docker-build-push`：CI 通过后构建 `backend/Dockerfile` 与 `frontend/Dockerfile`，推送至 GHCR（`ghcr.io/<owner>/shopify-manager-{backend,frontend}:<sha>` 与 `:latest`）；PR 不构建推送。
  - `deploy`：在 WSL 中的 self-hosted runner（labels: `self-hosted`, `linux`, `wsl`）上生成 `.env`、执行 `docker compose pull && docker compose up -d`，并轮询 `http://127.0.0.1:<FRONTEND_PORT>/healthz` 健康检查；支持 `workflow_dispatch` 指定 `image_tag` 回滚/重布已有镜像。

## 子目录

当前无子目录。

## 使用说明

部署 runner 安装、GitHub Secrets/Variables 与 WSL Docker 前置配置见仓库根目录 `DEPLOYMENT.md`。
