from __future__ import annotations

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint

from app.models.base import Base, JSONType, created_at_col, id_col, updated_at_col


class ContentDraft(Base):
    __tablename__ = "content_draft"
    __table_args__ = (UniqueConstraint("spu_id", "store_id", "revision", name="uq_content_revision"),)

    id = id_col()
    spu_id = Column(String(36), ForeignKey("spu.id"), nullable=False, index=True)
    store_id = Column(String(36), nullable=False, index=True)
    revision = Column(Integer, nullable=False, default=1)
    is_latest = Column(Boolean, nullable=False, default=True)
    status = Column(String(24), nullable=False, default="generated")
    title = Column(String(512), nullable=False, default="")
    body = Column(JSONType, nullable=False, default=dict)
    seo = Column(JSONType, nullable=False, default=dict)
    required_seo_snapshot = Column(JSONType, nullable=False, default=dict)
    referenced_asset_ids = Column(JSONType, nullable=False, default=list)
    checks = Column(JSONType, nullable=True)
    generated_by_ai = Column(Boolean, nullable=False, default=True)
    ai_meta = Column(JSONType, nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    published_by = Column(String(36), nullable=True)
    created_by = Column(String(36), nullable=False)
    updated_by = Column(String(36), nullable=True)
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)


class MediaGenDraft(Base):
    __tablename__ = "media_gen_draft"

    id = id_col()
    spu_id = Column(String(36), nullable=False, index=True)
    store_id = Column(String(36), nullable=True)
    params = Column(JSONType, nullable=False, default=dict)
    updated_by = Column(String(36), nullable=True)
    updated_at = updated_at_col()
    created_at = created_at_col()


class MediaGenTask(Base):
    __tablename__ = "media_gen_task"

    id = id_col()
    spu_id = Column(String(36), nullable=False, index=True)
    store_id = Column(String(36), nullable=True)
    params = Column(JSONType, nullable=False, default=dict)
    reference_images = Column(JSONType, nullable=False, default=list)
    workflow_template = Column(String(64), nullable=False, default="product_scene_v2")
    workflow_version = Column(String(32), nullable=False, default="1.0.0")
    candidate_count = Column(Integer, nullable=False, default=1)
    status = Column(String(24), nullable=False, default="queued")
    progress = Column(Integer, nullable=False, default=0)
    succeeded_count = Column(Integer, nullable=False, default=0)
    failed_count = Column(Integer, nullable=False, default=0)
    error_code = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    idempotency_key = Column(String(128), nullable=True, unique=True)
    agent_run_id = Column(String(36), nullable=True)
    created_by = Column(String(36), nullable=False)
    created_at = created_at_col()
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)


class MediaGenCandidate(Base):
    __tablename__ = "media_gen_candidate"
    __table_args__ = (UniqueConstraint("task_id", "seq", name="uq_media_candidate_task_seq"),)

    id = id_col()
    task_id = Column(String(36), ForeignKey("media_gen_task.id"), nullable=False, index=True)
    seq = Column(Integer, nullable=False)
    status = Column(String(24), nullable=False, default="pending")
    compliance_status = Column(String(16), nullable=False, default="checking")
    compliance_issues = Column(JSONType, nullable=False, default=list)
    object_ref = Column(Text, nullable=True)
    thumbnail_ref = Column(Text, nullable=True)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    mime_type = Column(String(64), nullable=True)
    size_bytes = Column(Integer, nullable=True)
    prompt_used = Column(Text, nullable=True)
    seed = Column(Integer, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    error_code = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    retry_count = Column(Integer, nullable=False, default=0)
    selected_asset_id = Column(String(36), nullable=True)
    selected_by = Column(String(36), nullable=True)
    selected_at = Column(DateTime(timezone=True), nullable=True)
    created_at = created_at_col()
    updated_at = updated_at_col()


class Asset(Base):
    __tablename__ = "asset"

    id = id_col()
    code = Column(String(32), nullable=False, unique=True)
    asset_type = Column(String(16), nullable=False, default="image")
    source = Column(String(24), nullable=False, default="manual_upload")
    file_id = Column(String(36), nullable=False)
    object_ref = Column(Text, nullable=False, default="")
    thumbnail_ref = Column(Text, nullable=True)
    mime_type = Column(String(64), nullable=False, default="image/png")
    size_bytes = Column(Integer, nullable=False, default=0)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    duration_ms = Column(Integer, nullable=True)
    store_id = Column(String(36), nullable=True)
    compliance_status = Column(String(16), nullable=False, default="passed")
    compliance_issues = Column(JSONType, nullable=False, default=list)
    usage_scope = Column(JSONType, nullable=False, default=dict)
    status = Column(String(16), nullable=False, default="active")
    created_by = Column(String(36), nullable=False)
    updated_by = Column(String(36), nullable=True)
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)


class ProductAsset(Base):
    __tablename__ = "product_asset"
    __table_args__ = (UniqueConstraint("spu_id", "asset_id", "role", name="uq_product_asset"),)

    id = id_col()
    spu_id = Column(String(36), ForeignKey("spu.id"), nullable=False, index=True)
    sku_id = Column(String(36), nullable=True)
    asset_id = Column(String(36), ForeignKey("asset.id"), nullable=False, index=True)
    role = Column(String(16), nullable=False)
    sort = Column(Integer, nullable=False, default=0)
    created_at = created_at_col()
