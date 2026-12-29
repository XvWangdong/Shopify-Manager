from __future__ import annotations

import re
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError, ValidationError
from sqlalchemy.orm import Session

from app.auth import ActorContext
from app.database import utcnow
from app.envelope import dt_str
from app.errors import DomainError, conflict, not_found
from app.shared.models import EventContract
from app.shared.services.audit import write_audit

EVENT_TYPE_RE = re.compile(r"^[a-z_]+(\.[a-z_]+){2,}$")
ALLOWED_PRODUCERS = frozenset(
    {"product", "marketing", "trade", "service", "finance", "intelligence", "platform", "shared", "agent"}
)


def _validation(field: str, reason: str, message: str) -> DomainError:
    return DomainError(
        "VALIDATION_ERROR",
        message,
        400,
        [{"field": field, "reason": reason, "message": message}],
    )


def _has_external_ref(value: Any) -> bool:
    if isinstance(value, dict):
        for key, item in value.items():
            if key == "$ref" and isinstance(item, str):
                if "://" in item or item.startswith("//"):
                    return True
            if _has_external_ref(item):
                return True
    elif isinstance(value, list):
        return any(_has_external_ref(item) for item in value)
    return False


def validate_payload_schema(schema: dict) -> None:
    if not isinstance(schema, dict) or not schema:
        raise DomainError(
            "SHARED_EVENT_CONTRACT_INVALID_SCHEMA",
            "payload_schema 必须为非空对象",
            422,
            [{"field": "payload_schema", "reason": "invalid_schema", "message": "payload_schema 非对象"}],
        )
    if _has_external_ref(schema):
        raise DomainError(
            "SHARED_EVENT_CONTRACT_INVALID_SCHEMA",
            "payload_schema 不允许外部 $ref",
            422,
            [{"field": "payload_schema", "reason": "external_ref", "message": "不允许外部 $ref"}],
        )
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as exc:
        raise DomainError(
            "SHARED_EVENT_CONTRACT_INVALID_SCHEMA",
            "payload_schema 不是合法 JSON Schema",
            422,
            [{"field": "payload_schema", "reason": "invalid_schema", "message": exc.message}],
        ) from exc


def validate_event_payload(db: Session, event_type: str, schema_version: int, payload: dict) -> None:
    contract = (
        db.query(EventContract)
        .filter(
            EventContract.event_type == event_type,
            EventContract.schema_version == schema_version,
            EventContract.status == "active",
        )
        .first()
    )
    if contract is None:
        return
    validator = Draft202012Validator(contract.payload_schema or {})
    errors = sorted(validator.iter_errors(payload), key=lambda e: list(e.absolute_path))
    if errors:
        first: ValidationError = errors[0]
        details = [
            {
                "field": "payload" + ("." + ".".join(str(p) for p in err.absolute_path) if err.absolute_path else ""),
                "reason": "schema_validation",
                "message": err.message,
            }
            for err in errors[:10]
        ]
        raise DomainError("SHARED_EVENT_PAYLOAD_INVALID", "事件 payload 不符合已注册契约", 422, details)


def contract_to_dict(row: EventContract) -> dict:
    return {
        "id": row.id,
        "event_type": row.event_type,
        "schema_version": row.schema_version,
        "producer": row.producer,
        "aggregate_type": row.aggregate_type,
        "payload_schema": row.payload_schema or {},
        "sample_payload": row.sample_payload,
        "owner": row.owner,
        "description": row.description,
        "status": row.status,
        "created_by": row.created_by,
        "created_at": dt_str(row.created_at),
        "updated_by": row.updated_by,
        "updated_at": dt_str(row.updated_at),
        "version": row.version,
    }


def list_contracts(
    db: Session,
    *,
    producer: str | None = None,
    status: str | None = None,
    event_type: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[EventContract], int]:
    query = db.query(EventContract)
    if producer:
        query = query.filter(EventContract.producer == producer)
    if status:
        query = query.filter(EventContract.status == status)
    if event_type:
        query = query.filter(EventContract.event_type == event_type)
    total = query.count()
    page = max(1, int(page or 1))
    page_size = min(100, max(1, int(page_size or 20)))
    rows = (
        query.order_by(EventContract.event_type.asc(), EventContract.schema_version.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return rows, total


def create_contract(db: Session, actor: ActorContext, data: dict) -> EventContract:
    event_type = str(data.get("event_type") or "").strip()
    if not event_type or len(event_type) > 96 or not EVENT_TYPE_RE.match(event_type):
        raise _validation("event_type", "invalid", "event_type 格式非法")
    schema_version = data.get("schema_version", 1)
    if isinstance(schema_version, bool) or not isinstance(schema_version, int) or schema_version < 1:
        raise _validation("schema_version", "invalid", "schema_version 必须为 ≥1 的整数")
    producer = str(data.get("producer") or "").strip()
    if producer not in ALLOWED_PRODUCERS:
        raise _validation("producer", "invalid", "producer 非法")
    aggregate_type = str(data.get("aggregate_type") or "").strip()
    if not aggregate_type or len(aggregate_type) > 48:
        raise _validation("aggregate_type", "invalid", "aggregate_type 非法")
    owner = str(data.get("owner") or "").strip()
    if not owner or len(owner) > 64:
        raise _validation("owner", "invalid", "owner 非法")
    description = data.get("description")
    if description is not None and not isinstance(description, str):
        raise _validation("description", "invalid", "description 必须为字符串")
    status = data.get("status", "draft")
    if status != "draft":
        raise DomainError("SHARED_EVENT_CONTRACT_INVALID_STATE", "新契约只能以 draft 状态创建", 422)
    payload_schema = data.get("payload_schema")
    validate_payload_schema(payload_schema)
    sample_payload = data.get("sample_payload")
    if sample_payload is not None and not isinstance(sample_payload, dict):
        raise _validation("sample_payload", "invalid", "sample_payload 必须为对象")
    if (
        db.query(EventContract)
        .filter(
            EventContract.event_type == event_type,
            EventContract.schema_version == schema_version,
        )
        .first()
        is not None
    ):
        raise conflict("SHARED_EVENT_CONTRACT_DUPLICATE", f"事件契约已存在: {event_type} v{schema_version}")
    now = utcnow()
    row = EventContract(
        event_type=event_type,
        schema_version=schema_version,
        producer=producer,
        aggregate_type=aggregate_type,
        payload_schema=payload_schema,
        sample_payload=sample_payload,
        owner=owner,
        description=description,
        status="draft",
        created_by=actor.user_id,
        created_at=now,
        updated_by=actor.user_id,
        updated_at=now,
        version=1,
    )
    db.add(row)
    db.flush()
    write_audit(
        db,
        actor=actor,
        action="shared.event_contract.create",
        resource_type="event_contract",
        resource_id=row.id,
        diff={
            "event_type": row.event_type,
            "schema_version": row.schema_version,
            "producer": row.producer,
            "status": row.status,
        },
    )
    return row


TRANSITIONS = {
    "activate": ("draft", "active"),
    "deprecate": ("active", "deprecated"),
    "retire": ("deprecated", "retired"),
}


def transition_contract(
    db: Session, actor: ActorContext, contract_id: str, action: str, data: dict
) -> EventContract:
    if action not in TRANSITIONS:
        raise _validation("action", "invalid", f"未知动作: {action}")
    row = db.get(EventContract, contract_id)
    if row is None:
        raise not_found("SHARED_EVENT_CONTRACT_NOT_FOUND", "事件契约不存在")
    version = data.get("version")
    if version is None or int(version) != row.version:
        raise conflict("VERSION_CONFLICT", "事件契约版本不一致，请刷新后重试")
    from_status, to_status = TRANSITIONS[action]
    if row.status != from_status:
        raise DomainError(
            "SHARED_EVENT_CONTRACT_INVALID_STATE",
            f"契约当前状态 {row.status} 不允许 {action}",
            422,
            {"current_status": row.status, "allowed_statuses": [from_status]},
        )
    old_status = row.status
    row.status = to_status
    row.updated_by = actor.user_id
    row.updated_at = utcnow()
    row.version = (row.version or 1) + 1
    db.flush()
    write_audit(
        db,
        actor=actor,
        action=f"shared.event_contract.{action}",
        resource_type="event_contract",
        resource_id=row.id,
        diff={"from": old_status, "to": to_status, "note": data.get("note")},
    )
    return row
