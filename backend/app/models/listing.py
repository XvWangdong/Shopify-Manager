from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Index, Integer, String, Text

from app.models.base import Base, JSONType, created_at_col, id_col, new_id, updated_at_col
from app.database import utcnow


class Listing(Base):
    __tablename__ = "listing"

    id = id_col()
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
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)


class ListingPublishRecord(Base):
    __tablename__ = "listing_publish_record"

    id = id_col()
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
    created_at = created_at_col()


class TimelineEvent(Base):
    __tablename__ = "timeline_events"
    __table_args__ = (
        Index("ix_timeline_entity", "entity_type", "entity_id", "created_at"),
        Index("ix_timeline_store", "store_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    entity_type = Column(String(32), nullable=False)
    entity_id = Column(String(36), nullable=False)
    event_type = Column(String(64), nullable=False)
    summary = Column(String(512), nullable=False, default="")
    payload = Column(JSONType, nullable=False, default=dict)
    actor_type = Column(String(16), nullable=False, default="user")
    actor_id = Column(String(36), nullable=True)
    store_id = Column(String(36), nullable=True)
    created_at = created_at_col()


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id = id_col()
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

    id = id_col()
    event_id = Column(String(64), nullable=False, unique=True)
    event_type = Column(String(96), nullable=False)
    idempotency_key = Column(String(160), nullable=True)
    status = Column(String(16), nullable=False, default="received")
    last_error = Column(Text, nullable=True)
    received_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    processed_at = Column(DateTime(timezone=True), nullable=True)


__all__ = [
    "Listing",
    "ListingPublishRecord",
    "TimelineEvent",
    "OutboxEvent",
    "EventInbox",
    "new_id",
]
