from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class CodeReserveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str = Field(min_length=1, max_length=32)
    code_type: str = Field(min_length=1, max_length=32)
    scope_key: str | None = Field(default=None, max_length=64)
    store_id: str | None = None
    count: int = Field(default=1, ge=1, le=100)


class InternalAuditLogCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    actor_type: Literal["user", "agent", "system"] = "system"
    actor_id: str | None = Field(default=None, max_length=36)
    actor_name: str | None = Field(default=None, max_length=128)
    action: str = Field(min_length=1, max_length=64)
    resource_type: str = Field(min_length=1, max_length=64)
    resource_id: str = Field(min_length=1, max_length=64)
    store_id: str | None = None
    result: Literal["success", "denied", "failed"] = "success"
    reason_code: str | None = Field(default=None, max_length=64)
    diff: dict[str, Any] | None = None
    request_id: str | None = Field(default=None, max_length=64)
    trace_id: str | None = Field(default=None, max_length=64)
    ip: str | None = Field(default=None, max_length=64)
    user_agent: str | None = Field(default=None, max_length=512)


class StoreCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=16, pattern=r"^[A-Z0-9][A-Z0-9_-]{1,15}$")
    name: str = Field(min_length=1, max_length=128)
    platform: str = Field(default="shopify", max_length=24)
    primary_domain: str | None = Field(default=None, max_length=256)
    timezone: str = Field(default="UTC", max_length=64)
    currency: str = Field(default="USD", min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    locale: str | None = Field(default=None, max_length=16)
    settings: dict[str, Any] = Field(default_factory=dict)
    onboarded_at: Any | None = None


class StoreUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=2, max_length=16)
    name: str | None = Field(default=None, min_length=1, max_length=128)
    platform: str | None = Field(default=None, max_length=24)
    primary_domain: str | None = Field(default=None, max_length=256)
    timezone: str | None = Field(default=None, max_length=64)
    currency: str | None = Field(default=None, min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    locale: str | None = Field(default=None, max_length=16)
    settings: dict[str, Any] | None = None
    version: int = Field(ge=1)


class StoreStatusAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    reason: str | None = Field(default=None, max_length=512)


class DictionaryTypeCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]{1,63}$")
    name: str = Field(min_length=1, max_length=128)
    description: str | None = Field(default=None, max_length=256)


class DictionaryItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}$")
    label: str = Field(min_length=1, max_length=128)
    label_en: str | None = Field(default=None, max_length=128)
    sort: int = 0
    ext: dict[str, Any] = Field(default_factory=dict)
    status: str = Field(default="active", pattern=r"^(active|disabled)$")


class DictionaryItemUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=1, max_length=64)
    label: str | None = Field(default=None, min_length=1, max_length=128)
    label_en: str | None = Field(default=None, max_length=128)
    sort: int | None = None
    ext: dict[str, Any] | None = None
    status: str | None = Field(default=None, pattern=r"^(active|disabled)$")
    version: int = Field(ge=1)


class FileRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str = Field(min_length=1, max_length=32)
    entity_type: str = Field(min_length=1, max_length=64)
    entity_id: str = Field(min_length=1, max_length=64)
    role: str = Field(default="attachment", min_length=1, max_length=32)


class FilePresignRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(min_length=1, max_length=256)
    mime_type: str = Field(min_length=1, max_length=128)
    size_bytes: int = Field(ge=1)
    purpose: str = Field(min_length=1, max_length=64)
    store_id: str | None = None
    is_shared: bool = False
    ref: FileRef | None = None


class FileCompleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_id: str = Field(min_length=1, max_length=36)
    sha256: str | None = Field(default=None, max_length=64)


class FileDeleteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=512)
    version: int | None = Field(default=None, ge=1)
    force: bool = False


class FileLinkCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    domain: str = Field(min_length=1, max_length=32)
    entity_type: str = Field(min_length=1, max_length=64)
    entity_id: str = Field(min_length=1, max_length=64)
    role: str = Field(default="attachment", min_length=1, max_length=32)
    store_id: str | None = None


class FileScanResultRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scan_status: Literal["passed", "failed"]
    scan_result: dict[str, Any] | None = None
    scanner: str | None = Field(default=None, max_length=64)


class EventContractCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_type: str = Field(min_length=1, max_length=96)
    schema_version: int = Field(default=1, ge=1)
    producer: str = Field(min_length=1, max_length=32)
    aggregate_type: str = Field(min_length=1, max_length=48)
    payload_schema: dict[str, Any]
    sample_payload: dict[str, Any] | None = None
    owner: str = Field(min_length=1, max_length=64)
    description: str | None = None
    status: str = "draft"


class EventContractAction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int = Field(ge=1)
    note: str | None = Field(default=None, max_length=512)


class OutboxRetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    note: str | None = Field(default=None, max_length=512)
