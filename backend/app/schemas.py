from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class InputModel(BaseModel):
    model_config = ConfigDict(extra="ignore")


class CrawlTemplateCreate(InputModel):
    name: str
    source_type: str
    query: dict[str, Any] = Field(default_factory=dict)
    max_items: int = Field(default=50, ge=1, le=2000)
    dedupe_scope: str = "candidate_pool_and_batch"
    low_confidence_threshold: Decimal = Field(default=Decimal("0.800"), ge=0, le=1)
    duplicate_policy: str = "skip"
    target_store_id: str | None = None


class CrawlTaskCreate(InputModel):
    template_id: str | None = None
    source_type: str
    query: dict[str, Any] = Field(default_factory=dict)
    max_items: int = Field(default=50, ge=1, le=2000)
    dedupe_scope: str = "candidate_pool_and_batch"
    low_confidence_threshold: Decimal = Field(default=Decimal("0.800"), ge=0, le=1)
    duplicate_policy: str = "skip"
    target_store_id: str | None = None
    save_as_template: bool = False
    template_name: str | None = None


class CrawlConfirmRequest(InputModel):
    preview_item_ids: list[str] | None = None
    decisions: dict[str, Literal["import", "needs_review", "skip"]] = Field(default_factory=dict)


class BatchIdsRequest(InputModel):
    ids: list[str]


class CandidateTransferRequest(InputModel):
    target_store_id: str | None = None


class ManualReviewRequest(InputModel):
    note: str | None = None


class MarkDuplicateRequest(InputModel):
    matched_candidate_id: str | None = None
    note: str | None = None


class ReturnToCandidateRequest(InputModel):
    reason: str = ""
    version: int | None = None


class DueDiligenceCreate(InputModel):
    candidate_id: str
    target_store_id: str | None = None


class DueDiligencePatch(InputModel):
    product_cost: Decimal | None = Field(default=None, ge=0)
    logistics_cost: Decimal | None = Field(default=None, ge=0)
    sale_price: Decimal | None = Field(default=None, ge=0)
    target_roas: Decimal | None = Field(default=None, ge=0)
    platform_fee_pct: Decimal | None = Field(default=None, ge=0, le=1)
    refund_rate_pct: Decimal | None = Field(default=None, ge=0, le=1)
    ops_suggestion: dict[str, Any] | None = None
    version: int | None = None


class DueDiligenceDraft(InputModel):
    ops_suggestion: dict[str, Any] | None = None
    version: int | None = None


class DueDiligenceAction(InputModel):
    reason: str | None = None
    version: int | None = None


class SaveToLibrarySku(InputModel):
    code: str | None = None
    name: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    cost_baseline: Decimal | None = None
    suggested_price: Decimal | None = None


class SaveToLibraryRequest(InputModel):
    skus: list[SaveToLibrarySku] | None = None
    confirm_ai_unavailable: bool = False
    version: int | None = None


class GenerateAiRequest(InputModel):
    force: bool = False


class ManualUploadFile(InputModel):
    file_id: str
    role: str = "cover"


class ManualUploadRequest(InputModel):
    name: str
    category: str
    brand: str | None = None
    supplier: str | None = None
    sku_code: str
    cost_price: Decimal = Field(ge=0)
    suggested_price: Decimal = Field(ge=0)
    core_selling_points: list[str] = Field(default_factory=list)
    reason: str
    files: list[ManualUploadFile] = Field(default_factory=list)
    specs: dict[str, Any] = Field(default_factory=dict)


class ProductPatch(InputModel):
    name: str | None = None
    category: str | None = None
    brand: str | None = None
    supplier: str | None = None
    status: str | None = None
    cost_price: Decimal | None = Field(default=None, ge=0)
    suggested_price: Decimal | None = Field(default=None, ge=0)
    core_selling_points: list[str] | None = None
    specs: dict[str, Any] | None = None
    version: int | None = None


class SkuCreate(InputModel):
    code: str
    name: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    cost_baseline: Decimal = Field(default=Decimal("0"), ge=0)
    suggested_price: Decimal | None = Field(default=None, ge=0)


class ProductAssetLink(InputModel):
    asset_ids: list[str]
    role: str = "detail"
    sort: int | None = None


class SiteSeoUpsert(InputModel):
    store_code: str | None = None
    locale: str = "en-US"
    site_name: str = ""
    primary_color: str | None = None
    default_aspect_ratio: str = "1:1"
    title_template: str | None = None
    description_template: str | None = None
    keywords: list[str] = Field(default_factory=list)
    compliance_words: list[str] = Field(default_factory=list)
    timezone: str = "UTC"
    status: str = "active"


class ContentDraftCreate(InputModel):
    store_id: str
    instructions: str | None = None
    use_assets: list[str] | None = None


class ContentDraftPatch(InputModel):
    title: str | None = None
    body: dict[str, Any] | None = None
    seo: dict[str, Any] | None = None
    version: int | None = None


class ContentPublishRequest(InputModel):
    confirmed: bool = False
    note: str | None = None
    version: int | None = None


class ReferenceImage(InputModel):
    asset_id: str
    role: str = "main"
    is_primary: bool = False


class MediaGenParams(InputModel):
    spu_id: str | None = None
    store_id: str | None = None
    core_selling_points: list[str] = Field(default_factory=list)
    product_details: str | None = None
    reference_images: list[ReferenceImage] = Field(default_factory=list)
    reference_usage: Literal["subject_fidelity", "appearance_composition", "style_transfer"] = "subject_fidelity"
    reference_strength: Decimal = Field(default=Decimal("0.65"), ge=0, le=1)
    style_preset: Literal[
        "real_scene", "minimal_studio", "premium", "ugc_mobile", "infographic", "holiday_promo"
    ] = "real_scene"
    style_extra: str | None = None
    avoid_elements: list[str] = Field(default_factory=list)
    background_type: Literal["solid", "scene", "gradient", "transparent", "keep_original"] = "scene"
    background_color: str | None = None
    background_scene: str | None = None
    composition: Literal[
        "center_whitespace", "image_left_text_right", "image_right_text_left", "full_bleed"
    ] = "center_whitespace"
    asset_type: Literal["image", "video"] = "image"
    aspect_ratio: str = "1:1"
    resolution: int = Field(default=1536, ge=256, le=4096)
    count: int = Field(default=4, ge=1, le=8)
    workflow_template: str = "product_scene_v2"
    workflow_version: str = "1.0.0"
    draft_id: str | None = None

    @field_validator("background_color")
    @classmethod
    def _check_color(cls, value: str | None) -> str | None:
        if value is None:
            return value
        if not (len(value) == 7 and value.startswith("#") and all(c in "0123456789abcdefABCDEF" for c in value[1:])):
            raise ValueError("background_color 必须是合法 HEX（如 #FFFFFF）")
        return value


class MediaDraftCreate(InputModel):
    spu_id: str
    store_id: str | None = None
    params: dict[str, Any] = Field(default_factory=dict)


class MediaTaskCreate(MediaGenParams):
    draft_id: str | None = None


class MediaSelectRequest(InputModel):
    spu_id: str | None = None
    role: str | None = None
    store_id: str | None = None


class MediaRejectRequest(InputModel):
    reason: str | None = None


class MediaSuggestRequest(InputModel):
    spu_id: str
    store_id: str | None = None
    current_params: dict[str, Any] = Field(default_factory=dict)


class AssetRegisterRequest(InputModel):
    file_id: str
    asset_type: str = "image"
    store_id: str | None = None
    role: str | None = None
    spu_id: str | None = None
    sku_id: str | None = None
    object_ref: str = ""
    thumbnail_ref: str | None = None
    mime_type: str = "image/png"
    size_bytes: int = 0
    width: int | None = None
    height: int | None = None
    compliance_status: str = "passed"
    usage_scope: dict[str, Any] = Field(default_factory=dict)


class AssetPatch(InputModel):
    status: str | None = None
    usage_scope: dict[str, Any] | None = None
    version: int | None = None


class ListingPublishItem(InputModel):
    store_id: str
    content_draft_id: str | None = None


class ListingPublishRequest(InputModel):
    spu_id: str
    store_id: str | None = None
    content_draft_id: str | None = None
    items: list[ListingPublishItem] | None = None
    mode: Literal["publish", "update"] = "publish"

    @model_validator(mode="after")
    def _check_items(self) -> "ListingPublishRequest":
        if not self.items and not self.store_id:
            raise ValueError("store_id 或 items 至少提供一个")
        return self


class ListingActionRequest(InputModel):
    reason: str | None = None
    confirm: bool = False
