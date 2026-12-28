from __future__ import annotations

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.models.base import Base, JSONType, created_at_col, id_col, new_id, updated_at_col


class CrawlTemplate(Base):
    __tablename__ = "crawl_template"

    id = id_col()
    name = Column(String(128), nullable=False)
    source_type = Column(String(32), nullable=False)
    query = Column(JSONType, nullable=False, default=dict)
    max_items = Column(Integer, nullable=False, default=50)
    dedupe_scope = Column(String(16), nullable=False, default="candidate_pool_and_batch")
    low_confidence_threshold = Column(Numeric(4, 3), nullable=False, default=0.800)
    duplicate_policy = Column(String(16), nullable=False, default="skip")
    target_store_id = Column(String(36), nullable=True)
    owner_id = Column(String(36), nullable=False)
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)


class CrawlTask(Base):
    __tablename__ = "crawl_task"

    id = id_col()
    code = Column(String(32), nullable=False, unique=True)
    source_type = Column(String(32), nullable=False)
    query = Column(JSONType, nullable=False, default=dict)
    query_hash = Column(String(64), nullable=False, default="")
    max_items = Column(Integer, nullable=False, default=50)
    duplicate_policy = Column(String(16), nullable=False, default="skip")
    dedupe_scope = Column(String(16), nullable=False, default="candidate_pool_and_batch")
    low_confidence_threshold = Column(Numeric(4, 3), nullable=False, default=0.800)
    target_store_id = Column(String(36), nullable=True)
    status = Column(String(24), nullable=False, default="queued")
    stage = Column(String(24), nullable=False, default="parsing")
    progress = Column(Integer, nullable=False, default=0)
    stats = Column(JSONType, nullable=False, default=dict)
    error_code = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    idempotency_key = Column(String(128), nullable=True, unique=True)
    agent_run_id = Column(String(36), nullable=True)
    created_by = Column(String(36), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)

    artifacts = relationship("CrawlArtifact", back_populates="task", cascade="all, delete-orphan")
    preview_items = relationship("CrawlPreviewItem", back_populates="task", cascade="all, delete-orphan")


class CrawlArtifact(Base):
    __tablename__ = "crawl_artifact"

    id = id_col()
    task_id = Column(String(36), ForeignKey("crawl_task.id"), nullable=False, index=True)
    source_type = Column(String(32), nullable=False)
    source_url = Column(Text, nullable=False)
    artifact_type = Column(String(16), nullable=False, default="api_json")
    object_ref = Column(Text, nullable=False)
    sha256 = Column(String(64), nullable=False)
    mime_type = Column(String(64), nullable=False, default="application/json")
    size_bytes = Column(Integer, nullable=False, default=0)
    fetched_at = Column(DateTime(timezone=True), nullable=False)
    http_status = Column(Integer, nullable=True)
    request_meta = Column(JSONType, nullable=False, default=dict)
    replayable = Column(Boolean, nullable=False, default=True)

    task = relationship("CrawlTask", back_populates="artifacts")


class CrawlPreviewItem(Base):
    __tablename__ = "crawl_preview_item"
    __table_args__ = (UniqueConstraint("task_id", "source_url", name="uq_crawl_preview_task_url"),)

    id = id_col()
    task_id = Column(String(36), ForeignKey("crawl_task.id"), nullable=False, index=True)
    artifact_id = Column(String(36), ForeignKey("crawl_artifact.id"), nullable=True)
    source_type = Column(String(32), nullable=False)
    source_item_id = Column(String(128), nullable=True)
    source_url = Column(Text, nullable=False)
    title = Column(String(512), nullable=False)
    price_amount = Column(Numeric(18, 2), nullable=True)
    currency = Column(String(3), nullable=False, default="USD")
    category = Column(String(128), nullable=True)
    brand = Column(String(128), nullable=True)
    images = Column(JSONType, nullable=False, default=list)
    normalized_fields = Column(JSONType, nullable=False, default=dict)
    field_confidence = Column(JSONType, nullable=False, default=dict)
    confidence = Column(Numeric(4, 3), nullable=False, default=0.800)
    dedupe_key = Column(String(128), nullable=False)
    dedupe_status = Column(String(16), nullable=False, default="new")
    matched_candidate_id = Column(String(36), nullable=True)
    decision = Column(String(16), nullable=False, default="selectable")
    raw_artifact_ref = Column(String(36), nullable=True)
    created_at = created_at_col()

    task = relationship("CrawlTask", back_populates="preview_items")
