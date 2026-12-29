from __future__ import annotations

import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings
from app.database import JSONType, utcnow


def new_id() -> str:
    return str(uuid.uuid4())


def _id():
    return Column(String(36), primary_key=True, default=new_id)


def _big_id():
    return Column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)


def _created():
    return Column(DateTime(timezone=True), nullable=False, default=utcnow)


def _updated():
    return Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class SharedBase(DeclarativeBase):
    metadata = MetaData(schema=settings.shared_db_schema)


class Store(SharedBase):
    __tablename__ = "store"
    __table_args__ = (
        CheckConstraint("status IN ('active','disabled','archived')", name="ck_store_status"),
        CheckConstraint("length(currency) = 3", name="ck_store_currency_len"),
        Index("ix_store_status", "status"),
        Index(
            "uq_store_primary_domain",
            "primary_domain",
            unique=True,
            postgresql_where=text("primary_domain IS NOT NULL"),
            sqlite_where=text("primary_domain IS NOT NULL"),
        ),
    )

    id = _id()
    code = Column(String(16), nullable=False, unique=True)
    name = Column(String(128), nullable=False)
    platform = Column(String(24), nullable=False, default="shopify")
    primary_domain = Column(String(256), nullable=True)
    timezone = Column(String(64), nullable=False, default="UTC")
    currency = Column(String(3), nullable=False, default="USD")
    locale = Column(String(16), nullable=True)
    status = Column(String(16), nullable=False, default="active")
    settings = Column(JSONType, nullable=False, default=dict)
    onboarded_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(String(36), nullable=True)
    created_at = _created()
    updated_by = Column(String(36), nullable=True)
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class DictionaryType(SharedBase):
    __tablename__ = "dictionary_type"
    __table_args__ = (
        CheckConstraint("status IN ('active','disabled')", name="ck_dictionary_type_status"),
    )

    id = _id()
    code = Column(String(64), nullable=False, unique=True)
    name = Column(String(128), nullable=False)
    description = Column(String(256), nullable=True)
    is_system = Column(Boolean, nullable=False, default=False)
    status = Column(String(16), nullable=False, default="active")
    created_by = Column(String(36), nullable=True)
    created_at = _created()
    updated_by = Column(String(36), nullable=True)
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class DictionaryItem(SharedBase):
    __tablename__ = "dictionary_item"
    __table_args__ = (
        UniqueConstraint("type_id", "code", name="uq_dictionary_item_type_code"),
        CheckConstraint("status IN ('active','disabled')", name="ck_dictionary_item_status"),
        Index("ix_dictionary_item_type_status_sort", "type_id", "status", "sort"),
    )

    id = _id()
    type_id = Column(String(36), ForeignKey("dictionary_type.id"), nullable=False)
    code = Column(String(64), nullable=False)
    label = Column(String(128), nullable=False)
    label_en = Column(String(128), nullable=True)
    sort = Column(Integer, nullable=False, default=0)
    ext = Column(JSONType, nullable=False, default=dict)
    status = Column(String(16), nullable=False, default="active")
    created_by = Column(String(36), nullable=True)
    created_at = _created()
    updated_by = Column(String(36), nullable=True)
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class CodeSequence(SharedBase):
    __tablename__ = "code_sequence"
    __table_args__ = (
        UniqueConstraint("domain", "code_type", name="uq_code_sequence_domain_type"),
        CheckConstraint(
            "scope_policy IN ('none','store','daily','monthly','yearly','custom')",
            name="ck_code_sequence_scope_policy",
        ),
        CheckConstraint("width BETWEEN 1 AND 12", name="ck_code_sequence_width"),
        CheckConstraint("step > 0", name="ck_code_sequence_step"),
        CheckConstraint("status IN ('active','disabled')", name="ck_code_sequence_status"),
    )

    id = _id()
    domain = Column(String(32), nullable=False)
    code_type = Column(String(32), nullable=False)
    prefix = Column(String(16), nullable=False)
    code_template = Column(String(128), nullable=False, default="{prefix}{value}")
    width = Column(Integer, nullable=False, default=4)
    step = Column(Integer, nullable=False, default=1)
    scope_policy = Column(String(16), nullable=False, default="none")
    status = Column(String(16), nullable=False, default="active")
    description = Column(String(256), nullable=True)
    created_by = Column(String(36), nullable=True)
    created_at = _created()
    updated_by = Column(String(36), nullable=True)
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class CodeSequenceCounter(SharedBase):
    __tablename__ = "code_sequence_counter"
    __table_args__ = (
        UniqueConstraint("sequence_id", "scope_key", name="uq_code_sequence_counter_scope"),
        CheckConstraint("next_value > 0", name="ck_code_sequence_counter_value"),
    )

    id = _id()
    sequence_id = Column(String(36), ForeignKey("code_sequence.id"), nullable=False)
    scope_key = Column(String(64), nullable=False, default="")
    next_value = Column(BigInteger, nullable=False, default=1)
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class FileObject(SharedBase):
    __tablename__ = "file_object"
    __table_args__ = (
        UniqueConstraint("bucket", "object_key", name="uq_file_object_bucket_key"),
        CheckConstraint(
            "(is_shared AND store_id IS NULL) OR (NOT is_shared AND store_id IS NOT NULL)",
            name="ck_file_object_shared_store",
        ),
        CheckConstraint(
            "status IN ('pending_upload','pending_scan','available','quarantined','deleted')",
            name="ck_file_object_status",
        ),
        CheckConstraint("scan_status IN ('pending','passed','failed')", name="ck_file_object_scan_status"),
        Index("ix_file_object_store_purpose_created", "store_id", "purpose", "created_at"),
        Index("ix_file_object_source_domain_created", "source_domain", "created_at"),
        Index("ix_file_object_status_created", "status", "created_at"),
        Index("ix_file_object_sha256", "sha256"),
        Index("ix_file_object_expires_at", "expires_at"),
    )

    id = _id()
    store_id = Column(String(36), nullable=True)
    is_shared = Column(Boolean, nullable=False, default=False)
    source_domain = Column(String(32), nullable=False)
    purpose = Column(String(64), nullable=False)
    storage_provider = Column(String(24), nullable=False, default="s3")
    bucket = Column(String(128), nullable=False)
    object_key = Column(String(512), nullable=False)
    filename = Column(String(256), nullable=False)
    mime_type = Column(String(128), nullable=False)
    size_bytes = Column(BigInteger, nullable=False)
    sha256 = Column(String(64), nullable=True)
    status = Column(String(16), nullable=False, default="pending_upload")
    scan_status = Column(String(16), nullable=False, default="pending")
    scan_result = Column(JSONType, nullable=True)
    quarantine_reason = Column(Text, nullable=True)
    uploaded_by = Column(String(36), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    created_at = _created()
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class FileLink(SharedBase):
    __tablename__ = "file_link"
    __table_args__ = (
        UniqueConstraint("file_id", "domain", "entity_type", "entity_id", "role", name="uq_file_link_entity"),
        Index("ix_file_link_entity", "domain", "entity_type", "entity_id"),
        Index("ix_file_link_store", "store_id"),
        Index("ix_file_link_file", "file_id"),
    )

    id = _id()
    file_id = Column(String(36), ForeignKey("file_object.id"), nullable=False)
    store_id = Column(String(36), nullable=True)
    domain = Column(String(32), nullable=False)
    entity_type = Column(String(64), nullable=False)
    entity_id = Column(String(64), nullable=False)
    role = Column(String(32), nullable=False, default="attachment")
    created_by = Column(String(36), nullable=True)
    created_at = _created()


class IdempotencyRecord(SharedBase):
    __tablename__ = "idempotency_record"
    __table_args__ = (
        UniqueConstraint("operation", "actor_key", "idempotency_key", name="uq_idempotency_operation_actor_key"),
        CheckConstraint("status IN ('in_progress','completed','failed')", name="ck_idempotency_status"),
        Index("ix_idempotency_expires_at", "expires_at"),
        Index("ix_idempotency_resource", "resource_type", "resource_id"),
    )

    id = _id()
    operation = Column(String(160), nullable=False)
    actor_key = Column(String(128), nullable=False)
    idempotency_key = Column(String(128), nullable=False)
    request_hash = Column(String(64), nullable=False)
    status = Column(String(16), nullable=False, default="in_progress")
    response_status = Column(Integer, nullable=True)
    response_body = Column(JSONType, nullable=True)
    response_ref = Column(Text, nullable=True)
    resource_type = Column(String(64), nullable=True)
    resource_id = Column(String(64), nullable=True)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = _created()
    completed_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)


class EventContract(SharedBase):
    __tablename__ = "event_contract"
    __table_args__ = (
        UniqueConstraint("event_type", "schema_version", name="uq_event_contract_type_version"),
        CheckConstraint(
            "status IN ('draft','active','deprecated','retired')", name="ck_event_contract_status"
        ),
        Index("ix_event_contract_producer_status", "producer", "status"),
        Index("ix_event_contract_status", "status"),
    )

    id = _id()
    event_type = Column(String(96), nullable=False)
    schema_version = Column(Integer, nullable=False, default=1)
    producer = Column(String(32), nullable=False)
    aggregate_type = Column(String(48), nullable=False)
    payload_schema = Column(JSONType, nullable=False, default=dict)
    sample_payload = Column(JSONType, nullable=True)
    owner = Column(String(64), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String(16), nullable=False, default="draft")
    created_by = Column(String(36), nullable=True)
    created_at = _created()
    updated_by = Column(String(36), nullable=True)
    updated_at = _updated()
    version = Column(Integer, nullable=False, default=1)


class OutboxEvent(SharedBase):
    __tablename__ = "outbox_event"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','publishing','published','failed','dead')", name="ck_outbox_event_status"
        ),
        Index("ix_outbox_event_status_next", "status", "next_attempt_at", "id"),
        Index("ix_outbox_event_producer_occurred", "producer", "occurred_at"),
        Index("ix_outbox_event_aggregate", "aggregate_type", "aggregate_id", "occurred_at"),
        Index("ix_outbox_event_type_created", "event_type", "created_at"),
    )

    id = _big_id()
    event_id = Column(String(64), nullable=False, unique=True)
    event_type = Column(String(96), nullable=False)
    schema_version = Column(Integer, nullable=False, default=1)
    occurred_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    producer = Column(String(32), nullable=False)
    aggregate_type = Column(String(48), nullable=False)
    aggregate_id = Column(String(64), nullable=False)
    store_id = Column(String(36), nullable=True)
    version = Column(Integer, nullable=False, default=1)
    idempotency_key = Column(String(160), nullable=False, unique=True)
    trace_id = Column(String(64), nullable=True)
    payload = Column(JSONType, nullable=False, default=dict)
    status = Column(String(16), nullable=False, default="pending")
    attempts = Column(Integer, nullable=False, default=0)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    locked_by = Column(String(64), nullable=True)
    next_attempt_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    last_error = Column(String(512), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    created_at = _created()


class InboxEvent(SharedBase):
    __tablename__ = "inbox_event"
    __table_args__ = (
        UniqueConstraint("consumer", "event_id", name="uq_inbox_event_consumer_event"),
        CheckConstraint(
            "status IN ('received','processing','processed','failed','skipped','dead')",
            name="ck_inbox_event_status",
        ),
        Index("ix_inbox_event_consumer_status", "consumer_domain", "status", "received_at"),
        Index("ix_inbox_event_type_received", "event_type", "received_at"),
        Index("ix_inbox_event_received", "received_at"),
    )

    id = _big_id()
    consumer_domain = Column(String(32), nullable=False)
    consumer = Column(String(96), nullable=False)
    event_id = Column(String(64), nullable=False)
    event_type = Column(String(96), nullable=False)
    idempotency_key = Column(String(160), nullable=True)
    store_id = Column(String(36), nullable=True)
    status = Column(String(16), nullable=False, default="received")
    attempts = Column(Integer, nullable=False, default=1)
    last_error = Column(Text, nullable=True)
    received_at = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)


class AuditLog(SharedBase):
    __tablename__ = "audit_log"
    __table_args__ = (
        CheckConstraint("result IN ('success','denied','failed')", name="ck_audit_log_result"),
        CheckConstraint("actor_type IN ('user','agent','system')", name="ck_audit_log_actor_type"),
        Index("ix_audit_log_resource", "resource_type", "resource_id", "created_at"),
        Index("ix_audit_log_actor", "actor_id", "created_at"),
        Index("ix_audit_log_action", "action", "created_at"),
        Index("ix_audit_log_store", "store_id", "created_at"),
        Index("ix_audit_log_created", "created_at"),
    )

    id = _big_id()
    actor_type = Column(String(16), nullable=False, default="user")
    actor_id = Column(String(36), nullable=True)
    actor_name = Column(String(128), nullable=True)
    agent_run_id = Column(String(36), nullable=True)
    action = Column(String(64), nullable=False)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(64), nullable=False)
    store_id = Column(String(36), nullable=True)
    result = Column(String(16), nullable=False, default="success")
    reason_code = Column(String(64), nullable=True)
    diff = Column(JSONType, nullable=True)
    ip = Column(String(64), nullable=True)
    user_agent = Column(String(512), nullable=True)
    request_id = Column(String(64), nullable=True)
    trace_id = Column(String(64), nullable=True)
    created_at = _created()
