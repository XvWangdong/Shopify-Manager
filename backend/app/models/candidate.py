from __future__ import annotations

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import relationship

from app.database import utcnow
from app.models.base import Base, JSONType, created_at_col, id_col, updated_at_col


class Candidate(Base):
    __tablename__ = "candidate"
    __table_args__ = (
        Index("ix_candidate_status_confidence", "status", "confidence"),
        Index("ix_candidate_dedupe_key", "dedupe_key"),
        Index("ix_candidate_target_store_status", "target_store_id", "status"),
    )

    id = id_col()
    code = Column(String(32), nullable=False, unique=True)
    title = Column(String(512), nullable=False)
    brand = Column(String(128), nullable=True)
    category = Column(String(128), nullable=True)
    source_type = Column(String(32), nullable=False)
    source_url = Column(Text, nullable=False)
    source_item_id = Column(String(128), nullable=True)
    thumbnail_url = Column(Text, nullable=True)
    images = Column(JSONType, nullable=False, default=list)
    price_amount = Column(Numeric(18, 2), nullable=True)
    currency = Column(String(3), nullable=False, default="USD")
    confidence = Column(Numeric(4, 3), nullable=False, default=0.800)
    field_confidence = Column(JSONType, nullable=False, default=dict)
    parsed_fields = Column(JSONType, nullable=False, default=dict)
    status = Column(String(24), nullable=False, default="pending")
    dedupe_key = Column(String(128), nullable=False)
    dedupe_status = Column(String(16), nullable=False, default="new")
    dedupe_group_key = Column(String(128), nullable=True)
    matched_candidate_id = Column(String(36), nullable=True)
    target_store_id = Column(String(36), nullable=True)
    crawl_task_id = Column(String(36), nullable=True, index=True)
    raw_artifact_id = Column(String(36), nullable=True)
    review_note = Column(Text, nullable=True)
    transferred_dd_id = Column(String(36), nullable=True)
    created_by = Column(String(36), nullable=False)
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)

    sources = relationship("CandidateSource", back_populates="candidate", cascade="all, delete-orphan")


class CandidateSource(Base):
    __tablename__ = "candidate_source"

    id = id_col()
    candidate_id = Column(String(36), ForeignKey("candidate.id"), nullable=False, index=True)
    source_type = Column(String(32), nullable=False)
    source_url = Column(Text, nullable=False)
    source_item_id = Column(String(128), nullable=True)
    crawl_task_id = Column(String(36), nullable=True)
    raw_artifact_id = Column(String(36), nullable=True)
    first_seen_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_seen_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    extra = Column(JSONType, nullable=False, default=dict)

    candidate = relationship("Candidate", back_populates="sources")


class CandidateDedupeLog(Base):
    __tablename__ = "candidate_dedupe_log"

    id = id_col()
    task_id = Column(String(36), nullable=False, index=True)
    preview_item_id = Column(String(36), nullable=True)
    dedupe_key = Column(String(128), nullable=False)
    source_type = Column(String(32), nullable=False)
    source_url = Column(Text, nullable=False)
    matched_candidate_id = Column(String(36), nullable=True)
    outcome = Column(String(24), nullable=False)
    created_at = created_at_col()


class DueDiligence(Base):
    __tablename__ = "due_diligence"
    __table_args__ = (
        Index("ix_dd_candidate_revision", "candidate_id", "revision"),
        Index("ix_dd_is_latest", "candidate_id", "is_latest"),
    )

    id = id_col()
    code = Column(String(32), nullable=False, unique=True)
    candidate_id = Column(String(36), ForeignKey("candidate.id"), nullable=False, index=True)
    target_store_id = Column(String(36), nullable=True)
    revision = Column(Integer, nullable=False, default=1)
    is_latest = Column(Boolean, nullable=False, default=True)
    status = Column(String(24), nullable=False, default="draft")
    product_cost = Column(Numeric(18, 4), nullable=True)
    logistics_cost = Column(Numeric(18, 4), nullable=True)
    sale_price = Column(Numeric(18, 4), nullable=True)
    target_roas = Column(Numeric(8, 3), nullable=True)
    platform_fee_pct = Column(Numeric(6, 4), nullable=True)
    refund_rate_pct = Column(Numeric(6, 4), nullable=True)
    currency = Column(String(3), nullable=False, default="USD")
    gross_profit = Column(Numeric(18, 4), nullable=True)
    unit_net_profit = Column(Numeric(18, 4), nullable=True)
    net_margin = Column(Numeric(9, 6), nullable=True)
    breakeven_roas = Column(Numeric(8, 3), nullable=True)
    ad_cost_per_unit = Column(Numeric(18, 4), nullable=True)
    potential_score = Column(Integer, nullable=True)
    risk_checks = Column(JSONType, nullable=False, default=list)
    ai_suggestion = Column(JSONType, nullable=False, default=dict)
    ops_suggestion = Column(JSONType, nullable=False, default=dict)
    saved_to_spu_id = Column(String(36), nullable=True)
    agent_run_id = Column(String(36), nullable=True)
    created_by = Column(String(36), nullable=False)
    updated_by = Column(String(36), nullable=True)
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)
