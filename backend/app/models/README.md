# backend/app/models

产品域全部 SQLAlchemy 数据表模型，统一放在 `__init__.py` 中（23 张表），供服务层、API、Agent 和 Alembic 迁移共用。字段与约束设计见 `spec/domains/product/data-model-design.md`。

## 文件

- `README.md`：本目录说明
- `__init__.py`：全部 ORM 模型与表定义，按业务分组：
  - 抓取：`CrawlTemplate`、`CrawlTask`、`CrawlArtifact`、`CrawlPreviewItem`
  - 候选品：`Candidate`、`CandidateSource`、`CandidateDedupeLog`
  - 尽调：`DueDiligence`
  - 产品库：`Spu`、`Sku`、`CatalogProvenance`、`SiteSeo`
  - 内容：`ContentDraft`
  - 素材：`MediaGenDraft`、`MediaGenTask`、`MediaGenCandidate`、`Asset`、`ProductAsset`
  - 上架：`Listing`、`ListingPublishRecord`
  - 公共/事件：`TimelineEvent`、`OutboxEvent`、`EventInbox`
