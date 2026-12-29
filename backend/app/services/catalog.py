from __future__ import annotations

from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import ActorContext, ensure_site_access
from app.envelope import dec_str, dt_str, page_result
from app.errors import DomainError
from app.models import (
    Asset,
    CatalogProvenance,
    ContentDraft,
    DueDiligence,
    Listing,
    ProductAsset,
    SiteSeo,
    Sku,
    Spu,
    TimelineEvent,
)
from app.schemas import (
    ManualUploadRequest,
    ProductAssetLink,
    ProductPatch,
    SiteSeoUpsert,
    SkuCreate,
)
from app.services.common import (
    add_timeline,
    emit_event,
    get_or_404,
    next_code,
    to_jsonable,
    utcnow,
)


def spu_brief(spu: Spu) -> dict[str, Any]:
    return {
        "id": spu.id,
        "code": spu.code,
        "name": spu.name,
        "category": spu.category,
        "brand": spu.brand,
        "supplier": spu.supplier,
        "source_type": spu.source_type,
        "source_dd_id": spu.source_dd_id,
        "source_candidate_id": spu.source_candidate_id,
        "status": spu.status,
        "cost_price": dec_str(spu.cost_price),
        "suggested_price": dec_str(spu.suggested_price),
        "currency": spu.currency,
        "core_selling_points": spu.core_selling_points or [],
        "specs": spu.specs or {},
        "images": spu.images or [],
        "created_by": spu.created_by,
        "updated_by": spu.updated_by,
        "created_at": dt_str(spu.created_at),
        "updated_at": dt_str(spu.updated_at),
        "version": spu.version,
    }


def sku_to_dict(sku: Sku) -> dict[str, Any]:
    return {
        "id": sku.id,
        "spu_id": sku.spu_id,
        "code": sku.code,
        "name": sku.name,
        "attributes": sku.attributes or {},
        "cost_baseline": dec_str(sku.cost_baseline),
        "suggested_price": dec_str(sku.suggested_price),
        "status": sku.status,
        "created_by": sku.created_by,
        "updated_by": sku.updated_by,
        "created_at": dt_str(sku.created_at),
        "updated_at": dt_str(sku.updated_at),
        "version": sku.version,
    }


def provenance_to_dict(prov: CatalogProvenance) -> dict[str, Any]:
    return {
        "id": prov.id,
        "spu_id": prov.spu_id,
        "source_type": prov.source_type,
        "source_dd_id": prov.source_dd_id,
        "uploaded_by": prov.uploaded_by,
        "uploaded_at": dt_str(prov.uploaded_at),
        "reason": prov.reason,
        "files": prov.files or [],
        "snapshot": prov.snapshot or {},
        "created_at": dt_str(prov.created_at),
    }


def asset_to_dict(asset: Asset) -> dict[str, Any]:
    return {
        "id": asset.id,
        "code": asset.code,
        "asset_type": asset.asset_type,
        "source": asset.source,
        "store_id": asset.store_id,
        "file_id": asset.file_id,
        "object_ref": asset.object_ref,
        "thumbnail_ref": asset.thumbnail_ref,
        "mime_type": asset.mime_type,
        "size_bytes": asset.size_bytes,
        "width": asset.width,
        "height": asset.height,
        "duration_ms": asset.duration_ms,
        "compliance_status": asset.compliance_status,
        "compliance_issues": asset.compliance_issues or [],
        "usage_scope": asset.usage_scope or {},
        "status": asset.status,
        "created_by": asset.created_by,
        "updated_by": asset.updated_by,
        "created_at": dt_str(asset.created_at),
        "updated_at": dt_str(asset.updated_at),
        "version": asset.version,
    }


def _timeline_to_dict(event: TimelineEvent) -> dict[str, Any]:
    return {
        "id": event.id,
        "entity_type": event.entity_type,
        "entity_id": event.entity_id,
        "event_type": event.event_type,
        "summary": event.summary,
        "payload": event.payload or {},
        "actor_type": event.actor_type,
        "actor_id": event.actor_id,
        "store_id": event.store_id,
        "created_at": dt_str(event.created_at),
    }


def _find_product(db: Session, actor: ActorContext, product_id: str) -> Spu:
    return get_or_404(db, Spu, product_id, "PRODUCT_PRODUCT_NOT_FOUND", "商品")


def _provenance_list(db: Session, spu_id: str) -> list[dict[str, Any]]:
    rows = (
        db.query(CatalogProvenance)
        .filter(CatalogProvenance.spu_id == spu_id)
        .order_by(CatalogProvenance.created_at.desc())
        .all()
    )
    return [provenance_to_dict(p) for p in rows]


def _asset_list(db: Session, spu_id: str, role: str | None = None) -> list[dict[str, Any]]:
    query = db.query(ProductAsset).filter(ProductAsset.spu_id == spu_id)
    if role:
        query = query.filter(ProductAsset.role == role)
    links = query.order_by(ProductAsset.sort.asc(), ProductAsset.created_at.asc()).all()
    result: list[dict[str, Any]] = []
    for link in links:
        asset = db.get(Asset, link.asset_id)
        if asset is None:
            continue
        item = asset_to_dict(asset)
        item.update(
            {
                "asset_id": asset.id,
                "product_asset_id": link.id,
                "link_id": link.id,
                "role": link.role,
                "sort": link.sort,
                "sku_id": link.sku_id,
            }
        )
        result.append(item)
    return result


def _dd_brief(dd: DueDiligence) -> dict[str, Any]:
    return {
        "id": dd.id,
        "code": dd.code,
        "candidate_id": dd.candidate_id,
        "revision": dd.revision,
        "status": dd.status,
        "is_latest": dd.is_latest,
        "potential_score": dd.potential_score,
        "sale_price": dec_str(dd.sale_price),
        "net_margin": dec_str(dd.net_margin),
        "saved_to_spu_id": dd.saved_to_spu_id,
        "updated_at": dt_str(dd.updated_at),
    }


def _product_related_dd(db: Session, spu: Spu) -> list[DueDiligence]:
    conditions = [DueDiligence.saved_to_spu_id == spu.id]
    if spu.source_dd_id:
        conditions.append(DueDiligence.id == spu.source_dd_id)
    return (
        db.query(DueDiligence)
        .filter(or_(*conditions))
        .order_by(DueDiligence.updated_at.desc())
        .all()
    )


def manual_upload(db: Session, actor: ActorContext, payload: ManualUploadRequest) -> dict[str, Any]:
    actor.require("product:catalog")
    if not payload.reason or not payload.reason.strip():
        raise DomainError(
            "VALIDATION_ERROR",
            "请求参数校验失败",
            400,
            [{"field": "reason", "reason": "required", "message": "reason 必填"}],
        )
    conflict = db.query(Sku.id).filter(Sku.code == payload.sku_code).first()
    if conflict is not None:
        raise DomainError("PRODUCT_SKU_DUPLICATE", "SKU 编码重复", 409, {"code": payload.sku_code})

    files = [{"file_id": f.file_id, "role": f.role} for f in payload.files]
    spu = Spu(
        code=next_code(db, Spu.code, "SPU-", start=1001, pad=4),
        name=payload.name,
        category=payload.category,
        brand=payload.brand,
        supplier=payload.supplier,
        source_type="manual_upload",
        source_dd_id=None,
        source_candidate_id=None,
        status="normal",
        cost_price=payload.cost_price,
        suggested_price=payload.suggested_price,
        currency="USD",
        core_selling_points=payload.core_selling_points or [],
        specs=to_jsonable(payload.specs or {}),
        images=to_jsonable(files),
        created_by=actor.user_id,
    )
    db.add(spu)
    db.flush()

    sku = Sku(
        spu_id=spu.id,
        code=payload.sku_code,
        name=payload.name[:256],
        attributes=to_jsonable(payload.specs or {}),
        cost_baseline=payload.cost_price,
        suggested_price=payload.suggested_price,
        status="active",
        created_by=actor.user_id,
    )
    db.add(sku)
    db.flush()

    prov = CatalogProvenance(
        spu_id=spu.id,
        source_type="manual_upload",
        source_dd_id=None,
        uploaded_by=actor.user_id,
        uploaded_at=utcnow(),
        reason=payload.reason,
        files=to_jsonable(files),
        snapshot=to_jsonable(
            {
                "name": payload.name,
                "category": payload.category,
                "brand": payload.brand,
                "supplier": payload.supplier,
                "sku_code": payload.sku_code,
                "cost_price": dec_str(payload.cost_price),
                "suggested_price": dec_str(payload.suggested_price),
                "core_selling_points": payload.core_selling_points or [],
            }
        ),
    )
    db.add(prov)
    db.flush()

    add_timeline(
        db,
        "spu",
        spu.id,
        "product.manual_uploaded",
        f"手动上传商品 {spu.code}：{payload.reason[:100]}",
        actor,
        payload={"reason": payload.reason, "sku_code": payload.sku_code},
    )
    emit_event(
        db,
        "product.product.created",
        "spu",
        spu.id,
        {
            "spu_id": spu.id,
            "code": spu.code,
            "source_type": "manual_upload",
            "sku_codes": [sku.code],
        },
        actor=actor,
        idempotency_key=f"product.product.created:{spu.id}",
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError("PRODUCT_SKU_DUPLICATE", "SKU 编码重复", 409, {"code": payload.sku_code}) from exc

    return {
        "spu": spu_brief(spu),
        "skus": [sku_to_dict(sku)],
        "provenance": provenance_to_dict(prov),
    }


def list_products(
    db: Session,
    actor: ActorContext,
    q: str | None = None,
    source_type: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(Spu)
    if source_type:
        query = query.filter(Spu.source_type == source_type)
    if status:
        query = query.filter(Spu.status == status)
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(Spu.name.ilike(like), Spu.code.ilike(like), Spu.brand.ilike(like))
        )
    total = query.count()
    page = max(page, 1)
    page_size = min(max(page_size, 1), 100)
    rows = (
        query.order_by(Spu.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    if not rows:
        return page_result([], page, page_size, total)
    ids = [s.id for s in rows]
    sku_counts = dict(
        db.query(Sku.spu_id, func.count(Sku.id)).filter(Sku.spu_id.in_(ids)).group_by(Sku.spu_id).all()
    )
    asset_counts = dict(
        db.query(ProductAsset.spu_id, func.count(ProductAsset.id))
        .filter(ProductAsset.spu_id.in_(ids))
        .group_by(ProductAsset.spu_id)
        .all()
    )
    site_counts = dict(
        db.query(Listing.spu_id, func.count(func.distinct(Listing.store_id)))
        .filter(Listing.spu_id.in_(ids))
        .group_by(Listing.spu_id)
        .all()
    )
    dd_by_spu: dict[str, DueDiligence] = {}
    dd_by_id: dict[str, DueDiligence] = {}
    source_dd_ids = [s.source_dd_id for s in rows if s.source_dd_id]
    dd_filter = [DueDiligence.saved_to_spu_id.in_(ids)]
    if source_dd_ids:
        dd_filter.append(DueDiligence.id.in_(source_dd_ids))
    for dd in db.query(DueDiligence).filter(or_(*dd_filter)).all():
        if dd.saved_to_spu_id:
            dd_by_spu.setdefault(dd.saved_to_spu_id, dd)
        dd_by_id[dd.id] = dd
    items: list[dict[str, Any]] = []
    for spu in rows:
        data = spu_brief(spu)
        data.update(
            {
                "sku_count": int(sku_counts.get(spu.id, 0)),
                "asset_count": int(asset_counts.get(spu.id, 0)),
                "site_count": int(site_counts.get(spu.id, 0)),
                "store_count": int(site_counts.get(spu.id, 0)),
            }
        )
        related = dd_by_spu.get(spu.id) or (dd_by_id.get(spu.source_dd_id) if spu.source_dd_id else None)
        data["related_dd"] = _dd_brief(related) if related is not None else None
        items.append(data)
    return page_result(items, page, page_size, total)


def get_product(db: Session, actor: ActorContext, product_id: str) -> dict[str, Any]:
    actor.require("product:read")
    spu = _find_product(db, actor, product_id)
    brief = spu_brief(spu)
    data = dict(brief)
    data.update(
        {
            "spu": brief,
            "skus": [
                sku_to_dict(s)
                for s in db.query(Sku).filter(Sku.spu_id == spu.id).order_by(Sku.created_at.asc()).all()
            ],
            "assets": _asset_list(db, spu.id),
            "provenance": _provenance_list(db, spu.id),
            "related_dd": [_dd_brief(dd) for dd in _product_related_dd(db, spu)],
            "contents": [
                {
                    "id": c.id,
                    "spu_id": c.spu_id,
                    "store_id": c.store_id,
                    "revision": c.revision,
                    "is_latest": c.is_latest,
                    "status": c.status,
                    "title": c.title,
                    "updated_at": dt_str(c.updated_at),
                    "created_at": dt_str(c.created_at),
                }
                for c in db.query(ContentDraft)
                .filter(ContentDraft.spu_id == spu.id)
                .order_by(ContentDraft.created_at.desc())
                .all()
            ],
            "timeline": [
                _timeline_to_dict(e)
                for e in db.query(TimelineEvent)
                .filter(TimelineEvent.entity_type == "spu", TimelineEvent.entity_id == spu.id)
                .order_by(TimelineEvent.created_at.asc(), TimelineEvent.id.asc())
                .all()
            ],
        }
    )
    return data


def patch_product(
    db: Session, actor: ActorContext, product_id: str, payload: ProductPatch
) -> dict[str, Any]:
    actor.require("product:catalog")
    spu = _find_product(db, actor, product_id)
    if payload.version is not None and int(payload.version) != int(spu.version):
        raise DomainError("VERSION_CONFLICT", "版本冲突，请刷新后重试", 409)
    for field in (
        "name",
        "category",
        "brand",
        "supplier",
        "status",
        "cost_price",
        "suggested_price",
        "core_selling_points",
        "specs",
    ):
        if field in payload.model_fields_set:
            value = getattr(payload, field)
            if field == "specs" and value is not None:
                value = to_jsonable(value)
            setattr(spu, field, value)
    spu.updated_by = actor.user_id
    spu.version = (spu.version or 1) + 1
    add_timeline(
        db,
        "spu",
        spu.id,
        "product.updated",
        f"商品 {spu.code} 更新主数据",
        actor,
        payload={"version": spu.version},
    )
    db.commit()
    return spu_brief(spu)


def provenance(db: Session, actor: ActorContext, product_id: str) -> list[dict[str, Any]]:
    actor.require("product:read")
    spu = _find_product(db, actor, product_id)
    return _provenance_list(db, spu.id)


def list_product_assets(
    db: Session, actor: ActorContext, product_id: str, role: str | None = None
) -> list[dict[str, Any]]:
    actor.require("product:read")
    spu = _find_product(db, actor, product_id)
    return _asset_list(db, spu.id, role=role)


def link_product_assets(
    db: Session, actor: ActorContext, product_id: str, payload: ProductAssetLink
) -> list[dict[str, Any]]:
    actor.require("product:catalog")
    spu = _find_product(db, actor, product_id)
    if not payload.asset_ids:
        raise DomainError(
            "VALIDATION_ERROR",
            "请求参数校验失败",
            400,
            [{"field": "asset_ids", "reason": "required", "message": "asset_ids 不能为空"}],
        )
    linked = 0
    for asset_id in payload.asset_ids:
        asset = db.get(Asset, asset_id)
        if asset is None:
            asset = db.query(Asset).filter(Asset.code == asset_id).first()
        if asset is None:
            raise DomainError("PRODUCT_ASSET_NOT_FOUND", "素材不存在", 404)
        if asset.store_id:
            ensure_site_access(actor, asset.store_id)
        if asset.status != "active" or asset.compliance_status != "passed":
            raise DomainError("PRODUCT_ASSET_NOT_USABLE", "素材不可用", 422)
        existing = (
            db.query(ProductAsset)
            .filter(
                ProductAsset.spu_id == spu.id,
                ProductAsset.asset_id == asset.id,
                ProductAsset.role == payload.role,
            )
            .first()
        )
        if existing is not None:
            if payload.sort is not None:
                existing.sort = payload.sort
            linked += 1
            continue
        if payload.sort is not None:
            sort = payload.sort
        else:
            max_sort = (
                db.query(func.max(ProductAsset.sort))
                .filter(ProductAsset.spu_id == spu.id, ProductAsset.role == payload.role)
                .scalar()
            )
            sort = int(max_sort or 0) + 1
        db.add(
            ProductAsset(
                spu_id=spu.id,
                sku_id=None,
                asset_id=asset.id,
                role=payload.role,
                sort=sort,
            )
        )
        linked += 1
    if linked:
        add_timeline(
            db,
            "spu",
            spu.id,
            "product.assets_linked",
            f"商品 {spu.code} 关联 {linked} 个素材",
            actor,
            payload={"asset_ids": payload.asset_ids, "role": payload.role},
        )
    db.commit()
    return _asset_list(db, spu.id)


def list_skus(db: Session, actor: ActorContext, product_id: str) -> list[dict[str, Any]]:
    actor.require("product:read")
    spu = _find_product(db, actor, product_id)
    rows = db.query(Sku).filter(Sku.spu_id == spu.id).order_by(Sku.created_at.asc()).all()
    return [sku_to_dict(s) for s in rows]


def add_sku(db: Session, actor: ActorContext, product_id: str, payload: SkuCreate) -> dict[str, Any]:
    actor.require("product:catalog")
    spu = _find_product(db, actor, product_id)
    conflict = db.query(Sku.id).filter(Sku.code == payload.code).first()
    if conflict is not None:
        raise DomainError("PRODUCT_SKU_DUPLICATE", "SKU 编码重复", 409, {"code": payload.code})
    sku = Sku(
        spu_id=spu.id,
        code=payload.code,
        name=payload.name or spu.name,
        attributes=to_jsonable(payload.attributes or {}),
        cost_baseline=payload.cost_baseline,
        suggested_price=payload.suggested_price,
        status="active",
        created_by=actor.user_id,
    )
    db.add(sku)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise DomainError("PRODUCT_SKU_DUPLICATE", "SKU 编码重复", 409, {"code": payload.code}) from exc
    add_timeline(
        db,
        "spu",
        spu.id,
        "product.sku_added",
        f"商品 {spu.code} 新增 SKU {sku.code}",
        actor,
        payload={"sku_id": sku.id, "sku_code": sku.code},
    )
    db.commit()
    return sku_to_dict(sku)


def _default_store_code(store_id: str) -> str:
    if store_id == "store-s01":
        return "S01"
    return "S" + str(store_id)[-2:].upper()


def _seo_to_dict(seo: SiteSeo) -> dict[str, Any]:
    return {
        "id": seo.id,
        "store_id": seo.store_id,
        "store_code": seo.store_code,
        "locale": seo.locale,
        "site_name": seo.site_name,
        "primary_color": seo.primary_color,
        "default_aspect_ratio": seo.default_aspect_ratio,
        "title_template": seo.title_template,
        "description_template": seo.description_template,
        "keywords": seo.keywords or [],
        "compliance_words": seo.compliance_words or [],
        "timezone": seo.timezone,
        "status": seo.status,
        "created_at": dt_str(seo.created_at),
        "updated_by": seo.updated_by,
        "updated_at": dt_str(seo.updated_at),
        "version": seo.version,
    }


def get_site_seo(db: Session, actor: ActorContext, store_id: str) -> dict[str, Any]:
    actor.require("product:read")
    ensure_site_access(actor, store_id)
    seo = db.query(SiteSeo).filter(SiteSeo.store_id == store_id).first()
    if seo is None:
        raise DomainError("PRODUCT_SITE_SEO_NOT_FOUND", "站点 SEO 配置不存在", 404)
    return _seo_to_dict(seo)


def upsert_site_seo(
    db: Session, actor: ActorContext, store_id: str, payload: SiteSeoUpsert
) -> dict[str, Any]:
    actor.require("product:write")
    ensure_site_access(actor, store_id)
    seo = db.query(SiteSeo).filter(SiteSeo.store_id == store_id).first()
    if seo is None:
        seo = SiteSeo(
            store_id=store_id,
            store_code=payload.store_code or _default_store_code(store_id),
            locale=payload.locale,
            site_name=payload.site_name,
            primary_color=payload.primary_color,
            default_aspect_ratio=payload.default_aspect_ratio,
            title_template=payload.title_template,
            description_template=payload.description_template,
            keywords=to_jsonable(payload.keywords or []),
            compliance_words=to_jsonable(payload.compliance_words or []),
            timezone=payload.timezone,
            status=payload.status,
            updated_by=actor.user_id,
        )
        db.add(seo)
    else:
        seo.store_code = payload.store_code or seo.store_code or _default_store_code(store_id)
        seo.locale = payload.locale
        seo.site_name = payload.site_name
        seo.primary_color = payload.primary_color
        seo.default_aspect_ratio = payload.default_aspect_ratio
        seo.title_template = payload.title_template
        seo.description_template = payload.description_template
        seo.keywords = to_jsonable(payload.keywords or [])
        seo.compliance_words = to_jsonable(payload.compliance_words or [])
        seo.timezone = payload.timezone
        seo.status = payload.status
        seo.updated_by = actor.user_id
        seo.version = (seo.version or 1) + 1
    db.flush()
    add_timeline(
        db,
        "site_seo",
        seo.id,
        "site_seo.upserted",
        f"更新站点 {store_id} SEO 配置",
        actor,
        store_id=store_id,
        payload={"store_code": seo.store_code, "version": seo.version},
    )
    db.commit()
    return _seo_to_dict(seo)
