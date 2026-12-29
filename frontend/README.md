# frontend

前端代码目录：Shopify 管理后台前端（React 18 + TypeScript + Vite + Ant Design）。

## 子目录

- `src/`：前端源码目录，详见 `src/README.md`

## 文件

- `README.md`：本目录说明（目录职责、文件与子目录用途）
- `package.json`：依赖与脚本（dev/build/preview/typecheck/test/test:watch/test:coverage）
- `package-lock.json`：npm 依赖版本锁定文件
- `tsconfig.json`：TypeScript 编译配置
- `vite.config.ts`：Vite 开发/构建配置，含 Vitest 测试配置（jsdom、setup 文件）与 `/api` 开发代理
- `Dockerfile`：前端多阶段容器镜像（Node 22 构建 → Nginx 1.27 托管 `dist/`）
- `nginx.conf`：Nginx 配置（SPA 回退、`/api/` 与 `/healthz` 反向代理到 `backend:8000`、SSE 关闭缓冲）
- `.dockerignore`：Docker 构建忽略文件
- `index.html`：Vite 入口 HTML 与页面标题
- `.gitignore`：忽略 `node_modules/`、`dist/`、`coverage/`

## 启动与测试

```bash
npm install
npm run dev           # 开发服务器 http://localhost:5173
npm run build         # 生产构建
npm run typecheck     # TypeScript 类型检查
npm test              # 运行全部测试
npm run test:watch    # 监听模式
npm run test:coverage # 覆盖率
```

测试使用 Vitest + Testing Library（`@testing-library/react`、`@testing-library/jest-dom`、`@testing-library/user-event`），测试文件位于 `src/test/`。
