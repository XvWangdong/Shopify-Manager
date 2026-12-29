# backend/tests

后端自动化测试目录，使用 `pytest` 与 FastAPI `TestClient`，共 9 个测试文件、48 个用例（单元/流程/Agent/基础设施）。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识 `tests` 为 Python 包
- `conftest.py`：在导入应用前设置临时 SQLite `DATABASE_URL`；提供每个用例自动重置数据库、`platform_stub.reset()`、`agent_runtime_stub.reset()`，以及 `TestClient`、管理员/其他站点/Agent Header 和 `admin_actor` fixture
- `test_calc.py`：`services/calc.py` 中 `calculate_dd` 的单元测试（空值、缺输入、正常计算、分母为 0、负贡献、默认费率与退款）
- `test_product_flow.py`：产品域 F1–F5 全链路测试（抓取预览/确认/去重/幂等、尽调计算与审核转库、手动上传与来源、内容生成/合规/发布/归档、素材生成/选择/登记、Listing 发布/审批/拒绝/重试/下架、站点隔离与 Outbox 事件）
- `test_agent.py`：Agent 工具网关测试（33 个工具规格、R0/R2/R3 门槛、人工确认、路由 direct/auto/fallback、AI 建议接口）
- `test_langgraph.py`：LangGraph 主图与 5 子图结构、检查点持久化、尽调直跑、人工确认 interrupt/resume、平台审批 interrupt/resume
- `test_agent_api.py`：`/api/v1/agent` 接口测试（直接运行与 SSE 事件流、人工确认中断与恢复、取消与幂等、运行不存在返回 404 信封）
- `test_infra.py`：基础设施测试（Alembic 配置文件与迁移脚本存在、SQLite 升级可建表、RLS 策略 SQL 片段、Checkpointer 默认内存实现）
- `test_outbox_celery.py`：Outbox 与 Celery 测试（任务注册/路由/eager 模式、内外部事件分发、发布失败不标记、默认 no-op、各 Celery 任务调用对应服务、事件路由与 limit 限制）

## 运行方式

```powershell
cd backend
uv run pytest -q
```
