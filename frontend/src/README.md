# frontend/src

前端源码目录，按 UI 设计稿实现全部业务页面、壳层布局、Agent 副驾驶与登录认证页面。

## 子文件夹

- `pages/`：各业务域页面与通用页面模板；详见 `pages/README.md`。
- `test/`：Vitest + Testing Library 测试目录（setup 与测试用例）；详见 `test/README.md`。

## 文件

- `main.tsx`：React 挂载入口。
- `App.tsx`：路由、主题与页面分发。
- `components.tsx`：布局壳层、通用表格/看板/编辑器/审批/向导/矩阵/聊天组件与 Agent 抽屉。
- `data.ts`：页面元数据与 mock 数据（与 `spec/ui-draft/page-designs.md` 对齐）。
- `types.ts`：页面定义与通用类型。
- `styles.css`：全局样式与布局样式。
- `README.md`：说明本文件夹作用、文件与子文件夹作用。
