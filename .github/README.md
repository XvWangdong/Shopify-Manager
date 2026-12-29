# .github

GitHub 平台配置目录（当前包含 Actions 工作流）。

## 文件

- `README.md`：本目录说明
- `workflows/README.md`：工作流目录说明
- `workflows/ci-cd.yml`：CI/CD 流水线：后端测试、前端 typecheck/test/build、构建并推送 GHCR 镜像、部署到装有 GitHub Actions self-hosted runner 的 WSL Docker（`docker compose`）

## 子目录

- `workflows/`：GitHub Actions 工作流定义，详见 `workflows/README.md`。
