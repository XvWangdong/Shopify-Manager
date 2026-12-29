# frontend/src

前端源码目录：包含 UI 外壳与公共组件、全业务页面、页面配置数据、样式、以及测试。

## 子目录

- `api/`：后端 API 客户端（商品域真实接口、统一信封/错误/幂等键），详见 `api/README.md`
- `pages/`：各业务域页面与通用页面模板，详见 `pages/README.md`；商品域真实接入页面见 `pages/product/README.md`
- `test/`：Vitest + Testing Library 测试目录（setup、冒烟测试、商品域 API/页面测试），详见 `test/README.md`

## 文件

- `README.md`：本目录说明
- `main.tsx`：React 应用挂载入口，引入全局样式
- `App.tsx`：使用 HashRouter 和 Ant Design ConfigProvider 配置路由，把页面地址映射到对应页面组件
- `components.tsx`：应用外壳（侧边菜单/顶栏/布局）与通用模板：列表页、详情页、编辑页、向导页、收件箱、审批页、对话页、矩阵页、状态标签、页面头等
- `types.ts`：页面定义类型 `PageDef`，以及全部页面配置数据（PAGES/PAGE_BY_PATH 等：菜单、路径、PRD 映射），数据来源于 `spec/ui-draft/page-designs.md`
- `data.ts`：对 `types.ts` 中页面配置与类型的再导出入口
- `styles.css`：全局样式与布局样式
