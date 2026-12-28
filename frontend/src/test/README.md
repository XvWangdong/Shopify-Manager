# frontend/src/test

前端测试目录：使用 Vitest + Testing Library（React Testing Library + jest-dom + user-event），在 jsdom 环境下运行。

## 文件

- `README.md`：本目录说明
- `setup.ts`：测试环境初始化：注册 jest-dom 断言、每个用例后 cleanup、为 antd 补 `matchMedia` / `ResizeObserver` mock
- `app.test.tsx`：冒烟/组件测试：`App` 路由重定向、`StatusTag` 颜色映射、`GenericListPage` 渲染与操作、`WizardPage` 步骤切换

## 子目录

当前无子目录。

## 运行方式

```bash
npm test              # 全部测试
npm run test:watch    # 监听模式
npm run test:coverage # 覆盖率
```

测试文件命名为 `*.test.ts(x)`，放在 `src/` 下会被 Vitest 自动发现。
