from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.adapters import llm
from app.adapters.platform import platform_stub
from app.auth import ActorContext, ensure_site_access
from app.envelope import dt_str, page_result
from app.errors import business_error, conflict, not_found
from app.models import Asset, ContentDraft, SiteSeo, Spu
from app.schemas import ContentDraftCreate, ContentDraftPatch, ContentPublishRequest
from app.services.common import (
    add_timeline,
    emit_event,
    get_or_404,
    sha256_json,
    utcnow,
)


def _spu_brief(spu: Spu) -> dict[str, Any]:
    try:
        from app.services.catalog import spu_brief

        return spu_brief(spu)
    except Exception:  # pragma: no cover - fallback while parallel modules load
        return {
            "id": spu.id,
            "code": getattr(spu, "code", None),
            "name": getattr(spu, "name", None),
            "status": getattr(spu, "status", None),
            "category": getattr(spu, "category", None),
        }


def _asset_dict(asset: Asset) -> dict[str, Any]:
    try:
        from app.services.catalog import asset_to_dict

        return asset_to_dict(asset)
    except Exception:  # pragma: no cover - fallback while parallel modules load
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
            "compliance_status": asset.compliance_status,
            "status": asset.status,
            "created_at": dt_str(asset.created_at),
        }


def _resolve_spu(db: Session, spu_id: str) -> Spu:
    spu = db.get(Spu, spu_id) if spu_id else None
    if spu is None and spu_id:
        spu = db.query(Spu).filter(Spu.code == spu_id).first()
    if spu is None:
        raise not_found("PRODUCT_PRODUCT_NOT_FOUND", "商品不存在")
    return spu


def _seo_snapshot(seo: SiteSeo) -> dict[str, Any]:
    return {
        "store_id": seo.store_id,
        "store_code": seo.store_code,
        "locale": seo.locale,
        "site_name": seo.site_name,
        "primary_color": seo.primary_color,
        "default_aspect_ratio": seo.default_aspect_ratio,
        "title_template": seo.title_template,
        "description_template": seo.description_template,
        "keywords": list(seo.keywords or []),
        "compliance_words": list(seo.compliance_words or []),
        "timezone": seo.timezone,
    }


def _seo_from_snapshot(snapshot: dict[str, Any] | None) -> SimpleNamespace:
    data = snapshot or {}
    return SimpleNamespace(
        store_id=data.get("store_id"),
        store_code=data.get("store_code", ""),
        locale=data.get("locale", "en-US"),
        site_name=data.get("site_name", ""),
        primary_color=data.get("primary_color"),
        default_aspect_ratio=data.get("default_aspect_ratio", "1:1"),
        title_template=data.get("title_template"),
        description_template=data.get("description_template"),
        keywords=list(data.get("keywords") or []),
        compliance_words=list(data.get("compliance_words") or []),
        timezone=data.get("timezone", "UTC"),
    )


def _seo_cfg_for_content(db: Session, content: ContentDraft) -> Any:
    seo = db.query(SiteSeo).filter(SiteSeo.store_id == content.store_id).first()
    if seo is not None:
        return seo
    return _seo_from_snapshot(content.required_seo_snapshot or {})


def content_hash(title: str | None, body: Any, seo: Any) -> str:
    return sha256_json({"title": title or "", "body": body or {}, "seo": seo or {}})


def _issue(field: str, message: str) -> dict[str, str]:
    return {"field": field, "message": message}


def run_checks(title: str | None, body: Any, seo: Any, seo_cfg: Any) -> dict[str, Any]:
    seo_data = seo if isinstance(seo, dict) else {}
    seo_issues: list[dict[str, str]] = []

    seo_title = seo_data.get("title")
    description = seo_data.get("description")
    slug = seo_data.get("slug")

    if not seo_title or not str(seo_title).strip():
        seo_issues.append(_issue("title", "SEO 标题不能为空"))
    elif len(str(seo_title)) > 120:
        seo_issues.append(_issue("title", "SEO 标题长度不能超过 120"))

    if not description or not str(description).strip():
        seo_issues.append(_issue("description", "SEO 描述不能为空"))
    elif len(str(description)) > 300:
        seo_issues.append(_issue("description", "SEO 描述长度不能超过 300"))

    if not slug or not str(slug).strip():
        seo_issues.append(_issue("slug", "SEO slug 不能为空"))
    elif len(str(slug)) > 120:
        seo_issues.append(_issue("slug", "SEO slug 长度不能超过 120"))

    compliance_issues: list[dict[str, str]] = []
    text = json.dumps({"title": title or "", "body": body or {}, "seo": seo_data}, ensure_ascii=False, default=str).lower()

    words = getattr(seo_cfg, "compliance_words", None) or []
    seen_words: set[str] = set()
    for word in words:
        if not word:
            continue
        w = str(word)
        key = w.lower()
        if key in seen_words:
            continue
        if key in text:
            seen_words.add(key)
            compliance_issues.append(_issue("compliance_words", f"包含禁用词/合规词：{w}"))

    if "<script" in text:
        compliance_issues.append(_issue("script", "内容包含禁止的 <script> 标签"))

    return {
        "seo": {"status": "passed" if not seo_issues else "failed", "issues": seo_issues},
        "compliance": {"status": "passed" if not compliance_issues else "failed", "issues": compliance_issues},
        "rules_version": "compliance@1.0",
        "checked_at": dt_str(utcnow()),
        "content_hash": content_hash(title, body, seo_data),
    }


def content_to_dict(db: Session, c: ContentDraft, detail: bool = False) -> dict[str, Any]:
    store = platform_stub.get_store(c.store_id) if c.store_id else {"store_id": c.store_id, "store_code": ""}
    data: dict[str, Any] = {
        "id": c.id,
        "spu_id": c.spu_id,
        "store_id": c.store_id,
        "store_code": store.get("store_code", ""),
        "revision": c.revision,
        "is_latest": c.is_latest,
        "status": c.status,
        "title": c.title,
        "body": c.body or {},
        "seo": c.seo or {},
        "required_seo_snapshot": c.required_seo_snapshot or {},
        "referenced_asset_ids": list(c.referenced_asset_ids or []),
        "checks": c.checks,
        "generated_by_ai": c.generated_by_ai,
        "ai_meta": c.ai_meta,
        "published_at": dt_str(c.published_at),
        "published_by": c.published_by,
        "created_by": c.created_by,
        "updated_by": c.updated_by,
        "created_at": dt_str(c.created_at),
        "updated_at": dt_str(c.updated_at),
        "version": c.version,
    }
    if detail:
        ids = list(c.referenced_asset_ids or [])
        assets: list[Asset] = []
        if ids:
            found = db.query(Asset).filter(Asset.id.in_(ids)).all()
            by_id = {a.id: a for a in found}
            assets = [by_id[i] for i in ids if i in by_id]
        data["referenced_assets"] = [_asset_dict(a) for a in assets]
    return data


def generate_draft(
    db: Session,
    actor: ActorContext,
    spu_id: str,
    payload: ContentDraftCreate,
    *,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:write")
    spu = _resolve_spu(db, spu_id)
    ensure_site_access(actor, payload.store_id)

    seo_cfg = db.query(SiteSeo).filter(SiteSeo.store_id == payload.store_id).first()
    if seo_cfg is None:
        raise not_found("PRODUCT_SITE_SEO_NOT_FOUND", "站点 SEO 配置不存在")
    if seo_cfg.status != "active":
        raise business_error("PRODUCT_SITE_SEO_NOT_CONFIGURED", "站点 SEO 未配置或未启用")

    allowed_assets = (
        db.query(Asset)
        .filter(
            Asset.status == "active",
            Asset.compliance_status == "passed",
            or_(Asset.store_id.is_(None), Asset.store_id == payload.store_id),
        )
        .order_by(Asset.created_at.asc(), Asset.id.asc())
        .all()
    )
    allowed_by_id = {a.id: a for a in allowed_assets}

    if payload.use_assets is not None:
        selected: list[Asset] = []
        for asset_id in payload.use_assets:
            asset = allowed_by_id.get(asset_id)
            if asset is None:
                raise business_error("PRODUCT_ASSET_NOT_USABLE", "素材未入库、合规未通过或不属于目标站点，不可引用")
            selected.append(asset)
        assets = selected
    else:
        assets = allowed_assets

    draft = llm.generate_content_draft(spu, seo_cfg, assets, payload.instructions)
    checks = run_checks(draft["title"], draft["body"], draft["seo"], seo_cfg)
    status = (
        "generated"
        if checks["seo"]["status"] == "passed" and checks["compliance"]["status"] == "passed"
        else "compliance_failed"
    )

    max_rev = (
        db.query(func.max(ContentDraft.revision))
        .filter(ContentDraft.spu_id == spu.id, ContentDraft.store_id == payload.store_id)
        .scalar()
    )
    revision = int(max_rev or 0) + 1

    db.query(ContentDraft).filter(
        ContentDraft.spu_id == spu.id,
        ContentDraft.store_id == payload.store_id,
        ContentDraft.is_latest.is_(True),
    ).update({"is_latest": False}, synchronize_session=False)

    ai_meta = dict(draft.get("ai_meta") or {})
    ai_meta["agent_run_id"] = agent_run_id or actor.agent_run_id

    content = ContentDraft(
        spu_id=spu.id,
        store_id=payload.store_id,
        revision=revision,
        is_latest=True,
        status=status,
        title=draft["title"],
        body=draft["body"],
        seo=draft["seo"],
        required_seo_snapshot=_seo_snapshot(seo_cfg),
        referenced_asset_ids=draft.get("referenced_asset_ids") or [],
        checks=checks,
        generated_by_ai=True,
        ai_meta=ai_meta,
        created_by=actor.user_id,
        updated_by=actor.user_id,
        version=1,
    )
    db.add(content)
    db.flush()

    add_timeline(
        db,
        "content",
        content.id,
        "content.generated",
        f"生成详情页草稿 rev{revision}",
        actor,
        store_id=payload.store_id,
        payload={"content_id": content.id, "spu_id": spu.id, "revision": revision, "status": status},
    )
    emit_event(
        db,
        "product.content.generated",
        "content_draft",
        content.id,
        {
            "content_id": content.id,
            "spu_id": spu.id,
            "store_id": payload.store_id,
            "revision": revision,
            "status": status,
            "agent_run_id": ai_meta.get("agent_run_id"),
        },
        actor=actor,
        store_id=payload.store_id,
        idempotency_key=f"content.generated:{content.id}",
    )
    db.commit()
    db.refresh(content)
    return content_to_dict(db, content, detail=False)


def list_contents(
    db: Session,
    actor: ActorContext,
    spu_id: str,
    *,
    store_id: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    spu = _resolve_spu(db, spu_id)
    if store_id:
        ensure_site_access(actor, store_id)

    query = db.query(ContentDraft).filter(ContentDraft.spu_id == spu.id)
    if store_id:
        query = query.filter(ContentDraft.store_id == store_id)
    elif actor.site_ids is not None:
        query = query.filter(ContentDraft.store_id.in_(list(actor.site_ids)))
    if status:
        statuses = [s.strip() for s in status.split(",") if s.strip()]
        if statuses:
            query = query.filter(ContentDraft.status.in_(statuses))

    page = max(1, page or 1)
    page_size = min(100, max(1, page_size or 20))
    total = query.count()
    rows = (
        query.order_by(ContentDraft.revision.desc(), ContentDraft.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return page_result([content_to_dict(db, c) for c in rows], page, page_size, total)


def get_content(db: Session, actor: ActorContext, content_id: str) -> dict[str, Any]:
    actor.require("product:read")
    content = get_or_404(db, ContentDraft, content_id, "PRODUCT_CONTENT_NOT_FOUND", "详情页草稿")
    ensure_site_access(actor, content.store_id)
    return content_to_dict(db, content, detail=True)


def patch_content(
    db: Session,
    actor: ActorContext,
    content_id: str,
    payload: ContentDraftPatch,
) -> dict[str, Any]:
    actor.require("product:write")
    content = get_or_404(db, ContentDraft, content_id, "PRODUCT_CONTENT_NOT_FOUND", "详情页草稿")
    ensure_site_access(actor, content.store_id)

    if content.status == "published":
        raise business_error("PRODUCT_CONTENT_INVALID_STATE", "已发布详情页不可编辑")
    if payload.version is not None and payload.version != content.version:
        raise conflict("VERSION_CONFLICT", "内容版本冲突")

    if payload.title is not None:
        content.title = payload.title
    if payload.body is not None:
        content.body = payload.body
    if payload.seo is not None:
        content.seo = payload.seo

    content.status = "draft"
    content.checks = None
    content.version = (content.version or 1) + 1
    content.updated_by = actor.user_id
    content.updated_at = utcnow()

    add_timeline(
        db,
        "content",
        content.id,
        "content.edited",
        "人工编辑详情页草稿",
        actor,
        store_id=content.store_id,
        payload={"version": content.version},
    )
    db.commit()
    db.refresh(content)
    return content_to_dict(db, content, detail=False)


def check_content(db: Session, actor: ActorContext, content_id: str) -> dict[str, Any]:
    actor.require("product:write")
    content = get_or_404(db, ContentDraft, content_id, "PRODUCT_CONTENT_NOT_FOUND", "详情页草稿")
    ensure_site_access(actor, content.store_id)

    seo_cfg = _seo_cfg_for_content(db, content)
    checks = run_checks(content.title, content.body, content.seo, seo_cfg)
    content.checks = checks
    content.status = (
        "generated"
        if checks["seo"]["status"] == "passed" and checks["compliance"]["status"] == "passed"
        else "compliance_failed"
    )
    content.version = (content.version or 1) + 1
    content.updated_by = actor.user_id
    content.updated_at = utcnow()

    add_timeline(
        db,
        "content",
        content.id,
        "content.checked",
        f"SEO/合规检查：{content.status}",
        actor,
        store_id=content.store_id,
        payload={"checks": checks},
    )
    db.commit()
    db.refresh(content)
    return {"content": content_to_dict(db, content, detail=True), "checks": checks}


def publish_content(
    db: Session,
    actor: ActorContext,
    content_id: str,
    payload: ContentPublishRequest,
    *,
    idempotency_key: str | None = None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:publish")
    content = get_or_404(db, ContentDraft, content_id, "PRODUCT_CONTENT_NOT_FOUND", "详情页草稿")
    ensure_site_access(actor, content.store_id)

    if payload.version is not None and payload.version != content.version:
        raise conflict("VERSION_CONFLICT", "内容版本冲突")
    if not payload.confirmed:
        raise business_error("PRODUCT_CONTENT_CONFIRM_REQUIRED", "需人工确认后发布")

    checks = content.checks or {}
    expected_hash = content_hash(content.title, content.body, content.seo)
    seo_ok = (checks.get("seo") or {}).get("status") == "passed"
    compliance_ok = (checks.get("compliance") or {}).get("status") == "passed"
    if not checks or checks.get("content_hash") != expected_hash or not seo_ok or not compliance_ok:
        raise business_error("PRODUCT_CONTENT_COMPLIANCE_FAILED", "合规/SEO 未通过或检查已过期，禁止发布")

    now = utcnow()
    others = (
        db.query(ContentDraft)
        .filter(
            ContentDraft.spu_id == content.spu_id,
            ContentDraft.store_id == content.store_id,
            ContentDraft.status == "published",
            ContentDraft.id != content.id,
        )
        .all()
    )
    for old in others:
        old.status = "archived"
        old.updated_by = actor.user_id
        old.updated_at = now
        old.version = (old.version or 1) + 1

    content.status = "published"
    content.published_at = now
    content.published_by = actor.user_id
    content.updated_by = actor.user_id
    content.updated_at = now
    content.version = (content.version or 1) + 1

    add_timeline(
        db,
        "content",
        content.id,
        "content.published",
        f"人工确认发布详情页 rev{content.revision}",
        actor,
        store_id=content.store_id,
        payload={
            "content_id": content.id,
            "spu_id": content.spu_id,
            "store_id": content.store_id,
            "revision": content.revision,
            "published_by": actor.user_id,
            "note": payload.note,
            "agent_run_id": agent_run_id or actor.agent_run_id,
        },
    )
    emit_event(
        db,
        "product.content.published",
        "content_draft",
        content.id,
        {
            "content_id": content.id,
            "spu_id": content.spu_id,
            "store_id": content.store_id,
            "revision": content.revision,
            "published_by": actor.user_id,
            "agent_run_id": agent_run_id or actor.agent_run_id,
        },
        actor=actor,
        store_id=content.store_id,
        idempotency_key=f"content.published:{content.id}:{content.revision}",
    )
    db.commit()
    db.refresh(content)
    return content_to_dict(db, content, detail=True)


__all__ = [
    "content_hash",
    "run_checks",
    "content_to_dict",
    "generate_draft",
    "list_contents",
    "get_content",
    "patch_content",
    "check_content",
    "publish_content",
]
