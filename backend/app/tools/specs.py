from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, model_validator


class ToolSpec(BaseModel):
    name: str
    risk_level: Literal["R0", "R1", "R2", "R3"]
    auto_executable: bool
    required_permissions: frozenset[str]
    site_scope_required: bool = False
    approval_policy: Literal["none", "required", "r3_human_only"] = "none"
    gate_type: Literal["none", "human_confirm", "platform_approval"] = "none"
    idempotency: Literal["not_required", "optional", "required"] = "not_required"
    timeout_ms: int = 15000

    @model_validator(mode="after")
    def _validate_mapping(self) -> "ToolSpec":
        if self.risk_level in {"R0", "R1"}:
            if self.approval_policy != "none":
                raise ValueError(f"{self.risk_level} 工具 approval_policy 必须为 none")
        elif self.risk_level == "R2":
            if self.approval_policy != "required":
                raise ValueError("R2 工具 approval_policy 必须为 required")
            if self.gate_type == "none":
                raise ValueError("R2 工具 gate_type 不能为 none")
        elif self.risk_level == "R3":
            if self.approval_policy != "r3_human_only":
                raise ValueError("R3 工具 approval_policy 必须为 r3_human_only")
            if self.auto_executable:
                raise ValueError("R3 工具不可自动执行")
        return self


def _spec(
    name: str,
    risk_level: Literal["R0", "R1", "R2", "R3"],
    auto_executable: bool,
    permissions: set[str],
    *,
    site_scope: bool = False,
    approval_policy: Literal["none", "required", "r3_human_only"] = "none",
    gate_type: Literal["none", "human_confirm", "platform_approval"] = "none",
    idempotency: Literal["not_required", "optional", "required"] = "not_required",
    timeout_ms: int = 15000,
) -> ToolSpec:
    return ToolSpec(
        name=name,
        risk_level=risk_level,
        auto_executable=auto_executable,
        required_permissions=frozenset(permissions),
        site_scope_required=site_scope,
        approval_policy=approval_policy,
        gate_type=gate_type,
        idempotency=idempotency,
        timeout_ms=timeout_ms,
    )


_TOOL_SPEC_LIST: tuple[ToolSpec, ...] = (
    # R0 readonly (16)
    _spec("product.search_candidates", "R0", True, {"product:read"}),
    _spec("product.get_candidate", "R0", True, {"product:read"}),
    _spec("product.get_crawl_task", "R0", True, {"product:read"}),
    _spec("product.list_crawl_preview", "R0", True, {"product:read"}),
    _spec("product.search_due_diligences", "R0", True, {"product:read"}),
    _spec("product.get_due_diligence", "R0", True, {"product:read"}),
    _spec("product.calculate_due_diligence", "R0", True, {"product:read"}),
    _spec("product.get_dd_evidence", "R0", True, {"product:read"}),
    _spec("product.search_products", "R0", True, {"product:read"}),
    _spec("product.get_product", "R0", True, {"product:read"}),
    _spec("product.get_site_seo", "R0", True, {"product:read"}, site_scope=True),
    _spec("product.get_content", "R0", True, {"product:read"}, site_scope=True),
    _spec("product.search_assets", "R0", True, {"product:read"}, site_scope=True),
    _spec("product.get_media_task", "R0", True, {"product:read"}, site_scope=True),
    _spec(
        "product.precheck_listing_publish",
        "R0",
        True,
        {"product:read"},
        site_scope=True,
        timeout_ms=30000,
    ),
    _spec("product.get_listing", "R0", True, {"product:read"}, site_scope=True),
    # R1 auto draft/suggestion (9)
    _spec(
        "product.create_crawl_task",
        "R1",
        True,
        {"product:write"},
        idempotency="required",
        timeout_ms=10000,
    ),
    _spec(
        "product.create_due_diligence",
        "R1",
        True,
        {"product:dd"},
        idempotency="required",
    ),
    _spec(
        "product.save_due_diligence_suggestion",
        "R1",
        True,
        {"product:dd"},
        idempotency="required",
    ),
    _spec(
        "product.generate_content_draft",
        "R1",
        True,
        {"product:write"},
        site_scope=True,
        idempotency="required",
        timeout_ms=60000,
    ),
    _spec(
        "product.check_content_draft",
        "R1",
        True,
        {"product:write"},
        site_scope=True,
    ),
    _spec(
        "product.suggest_media_params",
        "R1",
        True,
        {"product:read"},
        site_scope=True,
    ),
    _spec(
        "product.submit_media_gen_task",
        "R1",
        True,
        {"product:write"},
        site_scope=True,
        idempotency="required",
        timeout_ms=30000,
    ),
    _spec(
        "product.cancel_crawl_task",
        "R1",
        True,
        {"product:write"},
        site_scope=True,
        idempotency="optional",
    ),
    _spec(
        "product.cancel_media_task",
        "R1",
        True,
        {"product:write"},
        site_scope=True,
        idempotency="optional",
    ),
    # R2 human_confirm (7)
    _spec(
        "product.confirm_crawl_import",
        "R2",
        False,
        {"product:write"},
        approval_policy="required",
        gate_type="human_confirm",
        idempotency="required",
    ),
    _spec(
        "product.save_due_diligence_to_library",
        "R2",
        False,
        {"product:dd"},
        approval_policy="required",
        gate_type="human_confirm",
        idempotency="required",
    ),
    _spec(
        "product.submit_due_diligence",
        "R2",
        False,
        {"product:dd"},
        approval_policy="required",
        gate_type="human_confirm",
        idempotency="required",
    ),
    _spec(
        "product.publish_content",
        "R2",
        False,
        {"product:publish"},
        site_scope=True,
        approval_policy="required",
        gate_type="human_confirm",
        idempotency="required",
    ),
    _spec(
        "product.select_media_candidate",
        "R2",
        False,
        {"product:asset_select"},
        site_scope=True,
        approval_policy="required",
        gate_type="human_confirm",
        idempotency="required",
    ),
    _spec(
        "product.retry_listing_publish",
        "R2",
        False,
        {"product:listing"},
        site_scope=True,
        approval_policy="required",
        gate_type="human_confirm",
        idempotency="required",
    ),
    _spec(
        "product.request_unpublish_listing",
        "R2",
        False,
        {"product:listing"},
        site_scope=True,
        approval_policy="required",
        gate_type="human_confirm",
        idempotency="required",
    ),
    # R2 platform_approval (1)
    _spec(
        "product.submit_listing_publish",
        "R2",
        True,
        {"product:listing"},
        site_scope=True,
        approval_policy="required",
        gate_type="platform_approval",
        idempotency="required",
    ),
)

PRODUCT_TOOL_SPECS: dict[str, ToolSpec] = {spec.name: spec for spec in _TOOL_SPEC_LIST}
