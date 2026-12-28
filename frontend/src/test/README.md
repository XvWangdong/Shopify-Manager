# frontend/src/test

前端测试目录，使用 Vitest + Testing Library（React Testing Library + jest-dom + user-event）在 jsdom 环境中运行。

## 子文件夹

无。

## 文件

- `setup.ts`：测试环境初始化，引入 jest-dom 断言、注册每次测试后的 cleanup，并补全 antd 在 jsdom 中需要的 `matchMedia` / `ResizeObserver` mock。
- `app.test.tsx`：冒烟与基础交互测试，覆盖 `App` 路由重定向、`StatusTag` 颜色映射、`GenericListPage` 渲染与搜索过滤、`WizardPage` 步骤切换。
- `README.md`：说明本测试文件夹作用及各文件作用。

## 运行方式

```bash
npm test          # 单次运行
npm run test:watch
npm run test:coverage
```

测试文件命名为 `*.test.ts(x)`，与源码同放在 `src/` 下会被 Vitest 自动发现。
