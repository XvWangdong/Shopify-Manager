# frontend/src/test

前端测试目录：使用 Vitest + Testing Library（React Testing Library + jest-dom + user-event），在 jsdom 环境下运行。

## 文件

- `README.md`：本目录说明
- `setup.ts`：测试环境初始化：注册 jest-dom 断言、每个用例后 cleanup、为 antd 补 `matchMedia` / `ResizeObserver` mock
- `app.test.tsx`：冒烟/组件测试：`App` 路由重定向、`StatusTag` 颜色映射、`GenericListPage` 渲染与操作、`WizardPage` 步骤切换
- `product.test.tsx`：商品域 API 客户端（统一信封解析、领域错误与 details、幂等键 Header、查询参数、错误提示）与 `SelectionCrawlPage` 真实 API 列表加载测试

## 子目录

当前无子目录。

## 运行方式

```bash
npm test              # 全部测试
npm run test:watch    # 监听模式
npm run test:coverage # 覆盖率
```

测试文件命名为 `*.test.ts(x)`，放在 `src/` 下会被 Vitest 自动发现。
