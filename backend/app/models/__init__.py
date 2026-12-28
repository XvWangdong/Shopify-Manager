from __future__ import annotations

import uuid

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint

from app.database import Base, JSONType, utcnow


def new_id() -> str:
    return str(uuid.uuid4())


def _id():
    return Column(String(36), primary_key=True, default=new_id)


def _created():
    return Column(DateTime(timezone=True), nullable=False, default=utcnow)


def _updated():
    return Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class CrawlTemplate(Base):
    __tablename__ = "crawl_template"
    id = _id()
    name = Column(String(128), nullable=False)
    source_type = Column(String(32), nullable=False)
    query = Column(JSONType, nullable=False, default=dict)
    max_items = Column(Integer, nullable=False, default=50)
    dedupe_scope = Column(String(16), nullable=False, default="candidate_pool_and_batch")
    low_confidence_threshold = Column(Numeric(4, 3), nullable=False, default=0.800)
    duplicate_policy = Column(String(16), nullable=False, default="skip")
    target_store_id = Column(String(36), nullable=True)
    owner_id = Column(String(36), nullable=False)
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class CrawlTask(Base):
    __tablename__ = "crawl_task"
    id = _id()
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
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class CrawlArtifact(Base):
    __tablename__ = "crawl_artifact"
    id = _id()
    task_id = Column(String(36), ForeignKey("crawl_task.id"), nullable=False, index=True)
    source_type = Column(String(32), nullable=False)
    source_url = Column(Text, nullable=False)
    artifact_type = Column(String(16), nullable=False, default="api_json")
    object_ref = Column(Text, nullable=False)
    sha256 = Column(String(64), nullable=False)
    mime_type = Column(String(64), nullable=False, default="application/json")
    size_bytes = Column(Integer, nullable=False, default=0)
    fetched_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    http_status = Column(Integer, nullable=True)
    request_meta = Column(JSONType, nullable=False, default=dict)
    replayable = Column(Boolean, nullable=False, default=True)


class CrawlPreviewItem(Base):
    __tablename__ = "crawl_preview_item"
    __table_args__ = (UniqueConstraint("task_id", "source_url", name="uq_crawl_preview_task_url"),)
    id = _id()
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
    created_at = _created()


class Candidate(Base):
    __tablename__ = "candidate"
    __table_args__ = (
        Index("ix_candidate_status_confidence", "status", "confidence"),
        Index("ix_candidate_dedupe_key", "dedupe_key"),
    )
    id = _id()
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
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class CandidateSource(Base):
    __tablename__ = "candidate_source"
    id = _id()
    candidate_id = Column(String(36), ForeignKey("candidate.id"), nullable=False, index=True)
    source_type = Column(String(32), nullable=False)
    source_url = Column(Text, nullable=False)
    source_item_id = Column(String(128), nullable=True)
    crawl_task_id = Column(String(36), nullable=True)
    raw_artifact_id = Column(String(36), nullable=True)
    first_seen_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_seen_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    extra = Column(JSONType, nullable=False, default=dict)


class CandidateDedupeLog(Base):
    __tablename__ = "candidate_dedupe_log"
    id = _id()
    task_id = Column(String(36), nullable=False, index=True)
    preview_item_id = Column(String(36), nullable=True)
    dedupe_key = Column(String(128), nullable=False)
    source_type = Column(String(32), nullable=False)
    source_url = Column(Text, nullable=False)
    matched_candidate_id = Column(String(36), nullable=True)
    outcome = Column(String(24), nullable=False)
    created_at = _created()


class DueDiligence(Base):
    __tablename__ = "due_diligence"
    __table_args__ = (
        Index("ix_dd_candidate_revision", "candidate_id", "revision"),
        Index("ix_dd_is_latest", "candidate_id", "is_latest"),
    )
    id = _id()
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
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class Spu(Base):
    __tablename__ = "spu"
    id = _id()
    code = Column(String(32), nullable=False, unique=True)
    name = Column(String(512), nullable=False)
    category = Column(String(128), nullable=False, default="")
    brand = Column(String(128), nullable=True)
    supplier = Column(String(128), nullable=True)
    source_type = Column(String(24), nullable=False)
    source_dd_id = Column(String(36), nullable=True, index=True)
    source_candidate_id = Column(String(36), nullable=True)
    status = Column(String(16), nullable=False, default="normal")
    cost_price = Column(Numeric(18, 4), nullable=False, default=0)
    suggested_price = Column(Numeric(18, 4), nullable=False, default=0)
    currency = Column(String(3), nullable=False, default="USD")
    core_selling_points = Column(JSONType, nullable=False, default=list)
    specs = Column(JSONType, nullable=False, default=dict)
    images = Column(JSONType, nullable=False, default=list)
    created_by = Column(String(36), nullable=False)
    updated_by = Column(String(36), nullable=True)
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class Sku(Base):
    __tablename__ = "sku"
    id = _id()
    spu_id = Column(String(36), ForeignKey("spu.id"), nullable=False, index=True)
    code = Column(String(64), nullable=False, unique=True)
    name = Column(String(256), nullable=True)
    attributes = Column(JSONType, nullable=False, default=dict)
    cost_baseline = Column(Numeric(18, 4), nullable=False, default=0)
    suggested_price = Column(Numeric(18, 4), nullable=True)
    status = Column(String(16), nullable=False, default="active")
    created_by = Column(String(36), nullable=False)
    updated_by = Column(String(36), nullable=True)
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class CatalogProvenance(Base):
    __tablename__ = "catalog_provenance"
    id = _id()
    spu_id = Column(String(36), ForeignKey("spu.id"), nullable=False, index=True)
    source_type = Column(String(24), nullable=False)
    source_dd_id = Column(String(36), nullable=True)
    uploaded_by = Column(String(36), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    reason = Column(Text, nullable=False)
    files = Column(JSONType, nullable=False, default=list)
    snapshot = Column(JSONType, nullable=False, default=dict)
    created_at = _created()


class SiteSeo(Base):
    __tablename__ = "site_seo"
    id = _id()
    store_id = Column(String(36), nullable=False, unique=True)
    store_code = Column(String(16), nullable=False)
    locale = Column(String(16), nullable=False, default="en-US")
    site_name = Column(String(128), nullable=False, default="")
    primary_color = Column(String(16), nullable=True)
    default_aspect_ratio = Column(String(8), nullable=False, default="1:1")
    title_template = Column(String(256), nullable=True)
    description_template = Column(String(512), nullable=True)
    keywords = Column(JSONType, nullable=False, default=list)
    compliance_words = Column(JSONType, nullable=False, default=list)
    timezone = Column(String(64), nullable=False, default="UTC")
    status = Column(String(16), nullable=False, default="active")
    created_at = _created()
    updated_by = Column(String(36), nullable=True)
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class ContentDraft(Base):
    __tablename__ = "content_draft"
    __table_args__ = (UniqueConstraint("spu_id", "store_id", "revision", name="uq_content_revision"),)
    id = _id()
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
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class MediaGenDraft(Base):
    __tablename__ = "media_gen_draft"
    id = _id()
    spu_id = Column(String(36), nullable=False, index=True)
    store_id = Column(String(36), nullable=True)
    params = Column(JSONType, nullable=False, default=dict)
    updated_by = Column(String(36), nullable=True)
    updated_at = _updated()
    created_at = _created()


class MediaGenTask(Base):
    __tablename__ = "media_gen_task"
    id = _id()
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
    created_at = _created()
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)


class MediaGenCandidate(Base):
    __tablename__ = "media_gen_candidate"
    __table_args__ = (UniqueConstraint("task_id", "seq", name="uq_media_candidate_task_seq"),)
    id = _id()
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
    created_at = _created()
    updated_at = _updated()


class Asset(Base):
    __tablename__ = "asset"
    id = _id()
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
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class ProductAsset(Base):
    __tablename__ = "product_asset"
    __table_args__ = (UniqueConstraint("spu_id", "asset_id", "role", name="uq_product_asset"),)
    id = _id()
    spu_id = Column(String(36), ForeignKey("spu.id"), nullable=False, index=True)
    sku_id = Column(String(36), nullable=True)
    asset_id = Column(String(36), ForeignKey("asset.id"), nullable=False, index=True)
    role = Column(String(16), nullable=False)
    sort = Column(Integer, nullable=False, default=0)
    created_at = _created()


class Listing(Base):
    __tablename__ = "listing"
    __table_args__ = (UniqueConstraint("spu_id", "store_id", name="uq_listing_spu_store"),)
    id = _id()
    spu_id = Column(String(36), ForeignKey("spu.id"), nullable=False, index=True)
    sku_id = Column(String(36), nullable=True)
    store_id = Column(String(36), nullable=False, index=True)
    content_draft_id = Column(String(36), nullable=True)
    status = Column(String(16), nullable=False, default="not_published")
    previous_status = Column(String(16), nullable=True)
    platform = Column(String(24), nullable=False, default="shopify")
    platform_product_id = Column(String(128), nullable=True)
    platform_handle = Column(String(256), nullable=True)
    platform_admin_url = Column(Text, nullable=True)
    failure_code = Column(String(64), nullable=True)
    failure_message = Column(Text, nullable=True)
    last_published_at = Column(DateTime(timezone=True), nullable=True)
    last_synced_at = Column(DateTime(timezone=True), nullable=True)
    published_by = Column(String(36), nullable=True)
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class ListingPublishRecord(Base):
    __tablename__ = "listing_publish_record"
    id = _id()
    listing_id = Column(String(36), ForeignKey("listing.id"), nullable=False, index=True)
    action = Column(String(16), nullable=False, default="publish")
    attempt_no = Column(Integer, nullable=False, default=1)
    idempotency_key = Column(String(160), nullable=False, unique=True)
    status = Column(String(16), nullable=False, default="queued")
    request_summary = Column(JSONType, nullable=False, default=dict)
    response_summary = Column(JSONType, nullable=False, default=dict)
    error_code = Column(String(64), nullable=True)
    error_message = Column(Text, nullable=True)
    approval_id = Column(String(36), nullable=True, index=True)
    agent_run_id = Column(String(36), nullable=True)
    operator_id = Column(String(36), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=True)
    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = _created()


class TimelineEvent(Base):
    __tablename__ = "timeline_events"
    id = Column(Integer, primary_key=True, autoincrement=True)
    entity_type = Column(String(32), nullable=False)
    entity_id = Column(String(36), nullable=False)
    event_type = Column(String(64), nullable=False)
    summary = Column(String(512), nullable=False, default="")
    payload = Column(JSONType, nullable=False, default=dict)
    actor_type = Column(String(16), nullable=False, default="user")
    actor_id = Column(String(36), nullable=True)
    store_id = Column(String(36), nullable=True)
    created_at = _created()


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    id = _id()
    event_id = Column(String(64), nullable=False, unique=True)
    event_type = Column(String(96), nullable=False, index=True)
    occurred_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    producer = Column(String(24), nullable=False, default="product")
    aggregate_type = Column(String(48), nullable=False)
    aggregate_id = Column(String(36), nullable=False)
    store_id = Column(String(36), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    idempotency_key = Column(String(160), nullable=False, unique=True)
    trace_id = Column(String(64), nullable=True)
    payload = Column(JSONType, nullable=False, default=dict)
    published_at = Column(DateTime(timezone=True), nullable=True)


class EventInbox(Base):
    __tablename__ = "event_inbox"
    id = _id()
    event_id = Column(String(64), nullable=False, unique=True)
    event_type = Column(String(96), nullable=False)
    idempotency_key = Column(String(160), nullable=True)
    status = Column(String(16), nullable=False, default="received")
    last_error = Column(Text, nullable=True)
    received_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    processed_at = Column(DateTime(timezone=True), nullable=True)
