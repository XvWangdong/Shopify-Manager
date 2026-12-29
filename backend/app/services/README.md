# backend/app/services

产品域业务逻辑层：承载选品、尽调、产品库、内容、素材、上架各流程的状态校验、数据库读写、时间线与 Outbox 事件写入。路由层只做参数解析与调用服务。

设计依据见 `spec/domains/product/steps/` 对应步骤。

## 文件

- `README.md`：本目录说明
- `__init__.py`：标识包
- `common.py`：通用工具：时间/ID 生成、编号生成、`get_or_404`、时间线 `add_timeline`、Outbox `emit_event`、URL 归一化、JSON 哈希、去重键、分页等
- `calc.py`：尽调利润计算 `calculate_dd`（毛利、单件净利、净利率、盈亏平衡 ROAS、单件广告成本）
- `crawl.py`：抓取模板 CRUD、任务创建/预览/确认入库/取消/处理/去重、原始产物记录
- `candidates.py`：候选品列表/统计/详情/编辑/批量操作、人工新增、转尽调、转产品库、去重日志
- `due_diligence.py`：尽调创建/编辑/版本/计算/审核流/驳回/转产品库/AI 建议/证据/归档
- `catalog.py`：公司产品库 SPU/SKU 创建与编辑、手动上传、来源记录、素材关联、站点 SEO 读写
- `content.py`：详情页内容草稿生成、编辑、合规校验、发布、归档、站点化
- `media.py`：素材生成草稿、图片/视频任务处理、候选素材选用/废弃、素材登记与产品关联
- `listing.py`：Listing 草稿、预览、单个/批量发布、平台审批、重试、下架、结果回写与 Outbox 事件
