# frontend

本文件夹用于存放 Shopify 管理后台的前端代码（React 18 + TypeScript + Vite + Ant Design）。

## 子文件夹

- `src/`：前端源码目录；详见 `src/README.md`。

## 文件

- `README.md`：说明本文件夹的整体作用、文件与子文件夹作用。
- `package.json`：前端依赖与脚本（dev/build/typecheck/test/test:watch/test:coverage）。
- `tsconfig.json`：TypeScript 配置。
- `vite.config.ts`：Vite 构建配置与 Vitest 测试配置（jsdom 环境、setup 文件）。
- `index.html`：Vite 入口 HTML。
- `.gitignore`：忽略 `node_modules/`、`dist/`、`coverage/`。

## 测试

使用 Vitest + Testing Library（`@testing-library/react`、`@testing-library/jest-dom`、`@testing-library/user-event`），测试文件位于 `src/test/`。

```bash
npm test              # 单次运行
npm run test:watch    # 监听模式
npm run test:coverage # 运行并生成覆盖率报告
```
