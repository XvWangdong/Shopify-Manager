from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.engine import Connection

from app.shared.models import (  # noqa: F401
    CodeSequence,
    CodeSequenceCounter,
    DictionaryItem,
    DictionaryType,
    EventContract,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return str(uuid.uuid4())


DICTIONARY_TYPES: list[dict] = [
    {"code": "currency", "name": "币种", "description": "ISO 4217 币种"},
    {"code": "country", "name": "国家/地区", "description": "ISO 3166 国家/地区"},
    {"code": "timezone", "name": "时区", "description": "IANA 时区"},
    {"code": "unit", "name": "计量单位", "description": "重量/长度/件数单位"},
    {"code": "platform", "name": "平台", "description": "销售/连接平台"},
    {"code": "carrier", "name": "承运商", "description": "物流承运商"},
]

DICTIONARY_ITEMS: dict[str, list[dict]] = {
    "currency": [
        {"code": "USD", "label": "美元", "label_en": "US Dollar", "sort": 1, "ext": {"symbol": "$", "minor_unit": 2}},
        {"code": "EUR", "label": "欧元", "label_en": "Euro", "sort": 2, "ext": {"symbol": "€", "minor_unit": 2}},
        {"code": "GBP", "label": "英镑", "label_en": "British Pound", "sort": 3, "ext": {"symbol": "£", "minor_unit": 2}},
        {"code": "CAD", "label": "加元", "label_en": "Canadian Dollar", "sort": 4, "ext": {"symbol": "C$", "minor_unit": 2}},
        {"code": "AUD", "label": "澳元", "label_en": "Australian Dollar", "sort": 5, "ext": {"symbol": "A$", "minor_unit": 2}},
        {"code": "JPY", "label": "日元", "label_en": "Japanese Yen", "sort": 6, "ext": {"symbol": "¥", "minor_unit": 0}},
        {"code": "CNY", "label": "人民币", "label_en": "Chinese Yuan", "sort": 7, "ext": {"symbol": "¥", "minor_unit": 2}},
    ],
    "country": [
        {"code": "US", "label": "美国", "label_en": "United States", "sort": 1, "ext": {"iso3": "USA", "phone_prefix": "+1"}},
        {"code": "GB", "label": "英国", "label_en": "United Kingdom", "sort": 2, "ext": {"iso3": "GBR", "phone_prefix": "+44"}},
        {"code": "DE", "label": "德国", "label_en": "Germany", "sort": 3, "ext": {"iso3": "DEU", "phone_prefix": "+49"}},
        {"code": "CA", "label": "加拿大", "label_en": "Canada", "sort": 4, "ext": {"iso3": "CAN", "phone_prefix": "+1"}},
        {"code": "AU", "label": "澳大利亚", "label_en": "Australia", "sort": 5, "ext": {"iso3": "AUS", "phone_prefix": "+61"}},
        {"code": "JP", "label": "日本", "label_en": "Japan", "sort": 6, "ext": {"iso3": "JPN", "phone_prefix": "+81"}},
        {"code": "CN", "label": "中国", "label_en": "China", "sort": 7, "ext": {"iso3": "CHN", "phone_prefix": "+86"}},
    ],
    "timezone": [
        {"code": "UTC", "label": "UTC", "label_en": "UTC", "sort": 1, "ext": {"utc_offset": "+00:00"}},
        {"code": "America/Los_Angeles", "label": "洛杉矶", "label_en": "Los Angeles", "sort": 2, "ext": {"utc_offset": "-08:00"}},
        {"code": "America/New_York", "label": "纽约", "label_en": "New York", "sort": 3, "ext": {"utc_offset": "-05:00"}},
        {"code": "Europe/London", "label": "伦敦", "label_en": "London", "sort": 4, "ext": {"utc_offset": "+00:00"}},
        {"code": "Europe/Berlin", "label": "柏林", "label_en": "Berlin", "sort": 5, "ext": {"utc_offset": "+01:00"}},
        {"code": "Asia/Shanghai", "label": "上海", "label_en": "Shanghai", "sort": 6, "ext": {"utc_offset": "+08:00"}},
    ],
    "unit": [
        {"code": "piece", "label": "件", "label_en": "Piece", "sort": 1, "ext": {}},
        {"code": "kg", "label": "千克", "label_en": "Kilogram", "sort": 2, "ext": {}},
        {"code": "g", "label": "克", "label_en": "Gram", "sort": 3, "ext": {}},
        {"code": "lb", "label": "磅", "label_en": "Pound", "sort": 4, "ext": {}},
        {"code": "oz", "label": "盎司", "label_en": "Ounce", "sort": 5, "ext": {}},
        {"code": "cm", "label": "厘米", "label_en": "Centimeter", "sort": 6, "ext": {}},
        {"code": "in", "label": "英寸", "label_en": "Inch", "sort": 7, "ext": {}},
    ],
    "platform": [
        {"code": "shopify", "label": "Shopify", "label_en": "Shopify", "sort": 1, "ext": {}},
    ],
    "carrier": [
        {"code": "usps", "label": "USPS", "label_en": "USPS", "sort": 1, "ext": {}},
        {"code": "ups", "label": "UPS", "label_en": "UPS", "sort": 2, "ext": {}},
        {"code": "fedex", "label": "FedEx", "label_en": "FedEx", "sort": 3, "ext": {}},
        {"code": "dhl", "label": "DHL", "label_en": "DHL", "sort": 4, "ext": {}},
    ],
}

CODE_SEQUENCES: list[dict] = [
    {"domain": "product", "code_type": "candidate", "prefix": "C-", "code_template": "{prefix}{value}", "width": 4, "scope_policy": "none", "initial_next": 1001},
    {"domain": "product", "code_type": "dd", "prefix": "DD-", "code_template": "{prefix}{value}", "width": 4, "scope_policy": "none", "initial_next": 2001},
    {"domain": "product", "code_type": "spu", "prefix": "SPU-", "code_template": "{prefix}{value}", "width": 4, "scope_policy": "none", "initial_next": 1001},
    {"domain": "product", "code_type": "crawl_task", "prefix": "CR-", "code_template": "{prefix}{scope_key}-{value}", "width": 3, "scope_policy": "daily"},
    {"domain": "trade", "code_type": "order", "prefix": "SO-", "code_template": "{prefix}{value}", "width": 4, "scope_policy": "none", "initial_next": 8821},
    {"domain": "trade", "code_type": "purchase_order", "prefix": "PO-", "code_template": "{prefix}{value}", "width": 3, "scope_policy": "none", "initial_next": 102},
    {"domain": "platform", "code_type": "approval", "prefix": "AP-", "code_template": "{prefix}{value}", "width": 2, "scope_policy": "none", "initial_next": 1},
]


def _dictionary_type_id(conn: Connection, code: str) -> str | None:
    row = conn.execute(select(DictionaryType.__table__.c.id).where(DictionaryType.__table__.c.code == code)).first()
    return row[0] if row else None


def _seed_dictionaries(conn: Connection) -> None:
    now = _now()
    type_table = DictionaryType.__table__
    item_table = DictionaryItem.__table__
    for entry in DICTIONARY_TYPES:
        code = entry["code"]
        if _dictionary_type_id(conn, code) is None:
            conn.execute(
                type_table.insert().values(
                    id=_new_id(),
                    code=code,
                    name=entry["name"],
                    description=entry.get("description"),
                    is_system=True,
                    status="active",
                    created_by="system",
                    created_at=now,
                    updated_by="system",
                    updated_at=now,
                    version=1,
                )
            )
        type_id = _dictionary_type_id(conn, code)
        assert type_id is not None
        existing = {
            row[0]
            for row in conn.execute(
                select(item_table.c.code).where(item_table.c.type_id == type_id)
            ).all()
        }
        for item in DICTIONARY_ITEMS.get(code, []):
            if item["code"] in existing:
                continue
            conn.execute(
                item_table.insert().values(
                    id=_new_id(),
                    type_id=type_id,
                    code=item["code"],
                    label=item["label"],
                    label_en=item.get("label_en"),
                    sort=item.get("sort", 0),
                    ext=item.get("ext") or {},
                    status="active",
                    created_by="system",
                    created_at=now,
                    updated_by="system",
                    updated_at=now,
                    version=1,
                )
            )


def _seed_code_sequences(conn: Connection) -> None:
    now = _now()
    table = CodeSequence.__table__
    counter_table = CodeSequenceCounter.__table__
    for entry in CODE_SEQUENCES:
        existing = conn.execute(
            select(table.c.id).where(
                table.c.domain == entry["domain"], table.c.code_type == entry["code_type"]
            )
        ).first()
        if existing:
            seq_id = existing[0]
        else:
            seq_id = _new_id()
            conn.execute(
                table.insert().values(
                    id=seq_id,
                    domain=entry["domain"],
                    code_type=entry["code_type"],
                    prefix=entry["prefix"],
                    code_template=entry["code_template"],
                    width=entry["width"],
                    step=1,
                    scope_policy=entry["scope_policy"],
                    status="active",
                    description=None,
                    created_by="system",
                    created_at=now,
                    updated_by="system",
                    updated_at=now,
                    version=1,
                )
            )
        initial_next = entry.get("initial_next")
        if initial_next is None:
            continue
        has_counter = conn.execute(
            select(counter_table.c.id).where(
                counter_table.c.sequence_id == seq_id, counter_table.c.scope_key == ""
            )
        ).first()
        if has_counter:
            continue
        conn.execute(
            counter_table.insert().values(
                id=_new_id(),
                sequence_id=seq_id,
                scope_key="",
                next_value=initial_next,
                created_at=now,
                updated_at=now,
                version=1,
            )
        )


def _nullable_string() -> dict:
    return {"type": ["string", "null"]}


SHARED_EVENT_CONTRACTS: list[dict] = [
    {
        "event_type": "shared.store.status_changed",
        "aggregate_type": "store",
        "required": ["store_id", "code", "from", "to", "changed_by", "changed_at"],
        "properties": {
            "store_id": {"type": "string"},
            "code": {"type": "string"},
            "from": {"type": "string"},
            "to": {"type": "string"},
            "changed_by": {"type": "string"},
            "changed_at": {"type": "string"},
        },
        "description": "站点状态变更（disable/enable/archive）",
    },
    {
        "event_type": "shared.dictionary.updated",
        "aggregate_type": "dictionary_type",
        "required": ["type_code", "revision", "action", "item_id", "updated_at"],
        "properties": {
            "type_code": {"type": "string"},
            "revision": {"type": "integer"},
            "action": {"type": "string"},
            "item_id": _nullable_string(),
            "updated_at": {"type": "string"},
        },
        "description": "字典类型/字典项变更（缓存失效信号）",
    },
    {
        "event_type": "shared.file.ready",
        "aggregate_type": "file",
        "required": [
            "file_id",
            "store_id",
            "source_domain",
            "purpose",
            "mime_type",
            "size_bytes",
            "sha256",
        ],
        "properties": {
            "file_id": {"type": "string"},
            "store_id": _nullable_string(),
            "source_domain": {"type": "string"},
            "purpose": {"type": "string"},
            "mime_type": {"type": "string"},
            "size_bytes": {"type": "integer"},
            "sha256": _nullable_string(),
        },
        "description": "文件扫描通过并可用",
    },
    {
        "event_type": "shared.file.quarantined",
        "aggregate_type": "file",
        "required": ["file_id", "store_id", "source_domain", "purpose", "reason"],
        "properties": {
            "file_id": {"type": "string"},
            "store_id": _nullable_string(),
            "source_domain": {"type": "string"},
            "purpose": {"type": "string"},
            "reason": _nullable_string(),
        },
        "description": "文件扫描失败被隔离",
    },
    {
        "event_type": "shared.file.deleted",
        "aggregate_type": "file",
        "required": ["file_id", "store_id", "source_domain", "reason", "deleted_by"],
        "properties": {
            "file_id": {"type": "string"},
            "store_id": _nullable_string(),
            "source_domain": {"type": "string"},
            "reason": _nullable_string(),
            "deleted_by": _nullable_string(),
        },
        "description": "文件软删",
    },
]


def seed_shared_event_contracts(conn: Connection) -> None:
    now = _now()
    table = EventContract.__table__
    for spec in SHARED_EVENT_CONTRACTS:
        existing = conn.execute(
            select(table.c.id).where(
                table.c.event_type == spec["event_type"],
                table.c.schema_version == 1,
            )
        ).first()
        if existing:
            continue
        payload_schema = {
            "type": "object",
            "required": list(spec["required"]),
            "properties": spec["properties"],
        }
        conn.execute(
            table.insert().values(
                id=_new_id(),
                event_type=spec["event_type"],
                schema_version=1,
                producer="shared",
                aggregate_type=spec["aggregate_type"],
                payload_schema=payload_schema,
                sample_payload=None,
                owner="Shared",
                description=spec["description"],
                status="active",
                created_by="system",
                created_at=now,
                updated_by="system",
                updated_at=now,
                version=1,
            )
        )


def seed_shared_defaults(conn: Connection) -> None:
    _seed_dictionaries(conn)
    _seed_code_sequences(conn)
    seed_shared_event_contracts(conn)
