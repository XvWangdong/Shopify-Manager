from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.adapters import llm
from app.adapters.platform import platform_stub
from app.auth import ActorContext, ensure_site_access
from app.database import SessionLocal
from app.envelope import dt_str, page_result
from app.errors import business_error, conflict, not_found
from app.models import (
    Asset,
    MediaGenCandidate,
    MediaGenDraft,
    MediaGenTask,
    ProductAsset,
    SiteSeo,
    Spu,
)
from app.schemas import (
    AssetPatch,
    AssetRegisterRequest,
    MediaDraftCreate,
    MediaSelectRequest,
    MediaSuggestRequest,
    MediaTaskCreate,
)
from app.services.common import (
    add_timeline,
    emit_event,
    get_or_404,
    new_id,
    next_code,
    utcnow,
)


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
            "duration_ms": asset.duration_ms,
            "compliance_status": asset.compliance_status,
            "compliance_issues": list(asset.compliance_issues or []),
            "usage_scope": asset.usage_scope or {},
            "status": asset.status,
            "created_by": asset.created_by,
            "created_at": dt_str(asset.created_at),
            "updated_at": dt_str(asset.updated_at),
            "version": asset.version,
        }


def _resolve_spu_or_none(db: Session, spu_id: str | None) -> Spu | None:
    if not spu_id:
        return None
    spu = db.get(Spu, spu_id)
    if spu is None:
        spu = db.query(Spu).filter(Spu.code == spu_id).first()
    return spu


def draft_to_dict(draft: MediaGenDraft) -> dict[str, Any]:
    return {
        "id": draft.id,
        "spu_id": draft.spu_id,
        "store_id": draft.store_id,
        "params": draft.params or {},
        "updated_by": draft.updated_by,
        "updated_at": dt_str(draft.updated_at),
        "created_at": dt_str(draft.created_at),
    }


def candidate_to_dict(candidate: MediaGenCandidate) -> dict[str, Any]:
    return {
        "id": candidate.id,
        "task_id": candidate.task_id,
        "seq": candidate.seq,
        "status": candidate.status,
        "compliance_status": candidate.compliance_status,
        "compliance_issues": list(candidate.compliance_issues or []),
        "object_ref": candidate.object_ref,
        "thumbnail_ref": candidate.thumbnail_ref,
        "width": candidate.width,
        "height": candidate.height,
        "mime_type": candidate.mime_type,
        "size_bytes": candidate.size_bytes,
        "prompt_used": candidate.prompt_used,
        "seed": candidate.seed,
        "duration_ms": candidate.duration_ms,
        "error_code": candidate.error_code,
        "error_message": candidate.error_message,
        "retry_count": candidate.retry_count,
        "selected_asset_id": candidate.selected_asset_id,
        "selected_by": candidate.selected_by,
        "selected_at": dt_str(candidate.selected_at),
        "created_at": dt_str(candidate.created_at),
        "updated_at": dt_str(candidate.updated_at),
    }


def task_to_dict(db: Session, task: MediaGenTask, detail: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": task.id,
        "spu_id": task.spu_id,
        "store_id": task.store_id,
        "status": task.status,
        "progress": task.progress,
        "queue": "product.media",
        "workflow_template": task.workflow_template,
        "workflow_version": task.workflow_version,
        "params": task.params or {},
        "reference_images": list(task.reference_images or []),
        "candidate_count": task.candidate_count,
        "succeeded_count": task.succeeded_count,
        "failed_count": task.failed_count,
        "error_code": task.error_code,
        "error_message": task.error_message,
        "idempotency_key": task.idempotency_key,
        "agent_run_id": task.agent_run_id,
        "created_by": task.created_by,
        "created_at": dt_str(task.created_at),
        "started_at": dt_str(task.started_at),
        "finished_at": dt_str(task.finished_at),
    }
    if detail:
        candidates = (
            db.query(MediaGenCandidate)
            .filter(MediaGenCandidate.task_id == task.id)
            .order_by(MediaGenCandidate.seq.asc())
            .all()
        )
        data["candidates"] = [candidate_to_dict(c) for c in candidates]
    return data


def validate_params(db: Session, actor: ActorContext, payload: MediaTaskCreate) -> dict[str, Any]:
    spu = _resolve_spu_or_none(db, payload.spu_id)
    if spu is None:
        raise business_error("PRODUCT_MEDIA_SPU_REQUIRED", "未选择关联商品")

    if payload.store_id:
        ensure_site_access(actor, payload.store_id)

    refs = list(payload.reference_images or [])
    if not refs:
        raise business_error("PRODUCT_MEDIA_REF_IMAGE_REQUIRED", "未选择参考图")
    if len(refs) > 5:
        raise business_error("PRODUCT_MEDIA_REF_IMAGE_LIMIT", "参考图最多 5 张")
    if refs[0].is_primary is not True:
        raise business_error("PRODUCT_MEDIA_REF_IMAGE_LIMIT", "首张参考图必须为主参考")

    assets: list[Asset] = []
    for ref in refs:
        asset = db.get(Asset, ref.asset_id)
        if asset is None:
            raise not_found("PRODUCT_ASSET_NOT_FOUND", "素材不存在")
        if payload.store_id and asset.store_id is not None and asset.store_id != payload.store_id:
            raise business_error("PRODUCT_MEDIA_REF_IMAGE_LIMIT", "参考素材不属于目标站点")
        ensure_site_access(actor, asset.store_id)
        if asset.status != "active" or asset.compliance_status != "passed":
            raise business_error("PRODUCT_ASSET_NOT_USABLE", "参考素材未启用或合规未通过")
        assets.append(asset)

    seo = None
    if payload.store_id:
        seo = db.query(SiteSeo).filter(SiteSeo.store_id == payload.store_id).first()
        if seo is not None:
            words = [str(w) for w in (seo.compliance_words or []) if w]
            if words:
                parts = [
                    " ".join(str(p) for p in (payload.core_selling_points or [])),
                    str(payload.product_details or ""),
                    str(payload.style_extra or ""),
                    str(payload.background_scene or ""),
                ]
                text = " ".join(parts).lower()
                hits = [w for w in words if w.lower() in text]
                if hits:
                    raise business_error(
                        "PRODUCT_MEDIA_COMPLIANCE_FAILED",
                        f"素材参数包含合规禁用词：{'、'.join(hits)}",
                    )

    return {"spu": spu, "assets": assets, "site_seo": seo}


def list_drafts(
    db: Session,
    actor: ActorContext,
    *,
    spu_id: str | None = None,
    store_id: str | None = None,
) -> list[dict[str, Any]]:
    actor.require("product:read")
    query = db.query(MediaGenDraft)
    if spu_id:
        spu = _resolve_spu_or_none(db, spu_id)
        if spu is None:
            return []
        query = query.filter(MediaGenDraft.spu_id == spu.id)
    if store_id:
        ensure_site_access(actor, store_id)
        query = query.filter(MediaGenDraft.store_id == store_id)
    elif actor.site_ids is not None:
        query = query.filter(
            or_(MediaGenDraft.store_id.is_(None), MediaGenDraft.store_id.in_(list(actor.site_ids)))
        )
    rows = query.order_by(MediaGenDraft.updated_at.desc(), MediaGenDraft.created_at.desc()).all()
    return [draft_to_dict(d) for d in rows]


def create_draft(db: Session, actor: ActorContext, payload: MediaDraftCreate) -> dict[str, Any]:
    actor.require("product:write")
    spu = _resolve_spu_or_none(db, payload.spu_id)
    if spu is None:
        raise business_error("PRODUCT_MEDIA_SPU_REQUIRED", "未选择关联商品")
    if payload.store_id:
        ensure_site_access(actor, payload.store_id)

    draft = MediaGenDraft(
        spu_id=spu.id,
        store_id=payload.store_id,
        params=payload.params or {},
        updated_by=actor.user_id,
        updated_at=utcnow(),
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft_to_dict(draft)


def get_draft(db: Session, actor: ActorContext, draft_id: str) -> dict[str, Any]:
    actor.require("product:read")
    draft = get_or_404(db, MediaGenDraft, draft_id, "PRODUCT_MEDIA_DRAFT_NOT_FOUND", "素材参数草稿")
    if draft.store_id:
        ensure_site_access(actor, draft.store_id)
    return draft_to_dict(draft)


def create_task(
    db: Session,
    actor: ActorContext,
    payload: MediaTaskCreate,
    *,
    idempotency_key: str | None = None,
    agent_run_id: str | None = None,
) -> tuple[dict[str, Any], bool]:
    actor.require("product:write")
    if idempotency_key:
        existing = db.query(MediaGenTask).filter(MediaGenTask.idempotency_key == idempotency_key).first()
        if existing is not None:
            return task_to_dict(db, existing, detail=True), False

    validated = validate_params(db, actor, payload)
    spu: Spu = validated["spu"]

    params_json = payload.model_dump(mode="json")
    task = MediaGenTask(
        id=new_id(),
        spu_id=spu.id,
        store_id=payload.store_id,
        params=params_json,
        reference_images=[r.model_dump(mode="json") for r in payload.reference_images],
        workflow_template=payload.workflow_template,
        workflow_version=payload.workflow_version,
        candidate_count=payload.count,
        status="queued",
        progress=0,
        succeeded_count=0,
        failed_count=0,
        idempotency_key=idempotency_key,
        agent_run_id=agent_run_id or actor.agent_run_id,
        created_by=actor.user_id,
        created_at=utcnow(),
    )
    db.add(task)
    try:
        db.flush()
    except Exception:
        db.rollback()
        if idempotency_key:
            existing = db.query(MediaGenTask).filter(MediaGenTask.idempotency_key == idempotency_key).first()
            if existing is not None:
                return task_to_dict(db, existing, detail=True), False
        raise

    emit_event(
        db,
        "product.media.requested",
        "media_gen_task",
        task.id,
        {
            "task_id": task.id,
            "spu_id": task.spu_id,
            "store_id": task.store_id,
            "count": task.candidate_count,
            "workflow_template": task.workflow_template,
            "workflow_version": task.workflow_version,
            "agent_run_id": task.agent_run_id,
        },
        actor=actor,
        store_id=task.store_id,
        idempotency_key=f"media.requested:{task.id}",
    )
    db.commit()
    db.refresh(task)
    return task_to_dict(db, task, detail=True), True


def _emit_task_finished(db: Session, task: MediaGenTask, status: str) -> None:
    emit_event(
        db,
        "product.media.task_finished",
        "media_gen_task",
        task.id,
        {
            "task_id": task.id,
            "spu_id": task.spu_id,
            "store_id": task.store_id,
            "status": status,
            "succeeded_count": task.succeeded_count,
            "failed_count": task.failed_count,
            "agent_run_id": task.agent_run_id,
        },
        store_id=task.store_id,
        idempotency_key=f"media.task_finished:{task.id}:{status}",
    )


def process_task(task_id: str) -> None:
    db = SessionLocal()
    try:
        task = db.get(MediaGenTask, task_id)
        if task is None:
            return
        if task.status not in ("queued", "running"):
            return
        try:
            task.status = "running"
            task.started_at = task.started_at or utcnow()
            params = task.params or {}
            resolution = int(params.get("resolution") or 1536)
            count = int(task.candidate_count or 1)

            existing = (
                db.query(MediaGenCandidate)
                .filter(MediaGenCandidate.task_id == task.id)
                .order_by(MediaGenCandidate.seq.asc())
                .all()
            )
            if not existing:
                for seq in range(1, count + 1):
                    seed = int(hashlib.sha256(f"{task.id}:{seq}".encode("utf-8")).hexdigest()[:8], 16) % 2147483647
                    prompt = f"{params.get('style_preset', 'real_scene')}: {params.get('style_extra') or ''}; {params.get('background_scene') or ''}".strip()
                    db.add(
                        MediaGenCandidate(
                            id=new_id(),
                            task_id=task.id,
                            seq=seq,
                            status="generated",
                            compliance_status="passed",
                            compliance_issues=[],
                            object_ref=f"s3://media/candidates/{task.id}/{seq}.png",
                            thumbnail_ref=f"s3://media/candidates/{task.id}/{seq}-thumb.jpg",
                            width=resolution,
                            height=resolution,
                            mime_type="image/png",
                            size_bytes=524288,
                            prompt_used=prompt,
                            seed=seed,
                            duration_ms=1200,
                            retry_count=0,
                            created_at=utcnow(),
                            updated_at=utcnow(),
                        )
                    )
                db.flush()
                existing = (
                    db.query(MediaGenCandidate)
                    .filter(MediaGenCandidate.task_id == task.id)
                    .all()
                )

            succeeded = len([c for c in existing if c.status in ("generated", "selected")])
            task.status = "succeeded"
            task.progress = 100
            task.succeeded_count = succeeded
            task.failed_count = 0
            task.error_code = None
            task.error_message = None
            task.finished_at = utcnow()
            _emit_task_finished(db, task, "succeeded")
            db.commit()
        except Exception as exc:  # noqa: BLE001
            db.rollback()
            task = db.get(MediaGenTask, task_id)
            if task is None:
                return
            task.status = "failed"
            task.error_code = getattr(exc, "code", None) or "PRODUCT_MEDIA_TASK_FAILED"
            task.error_message = str(exc)
            task.failed_count = int(task.candidate_count or 0)
            task.finished_at = utcnow()
            _emit_task_finished(db, task, "failed")
            db.commit()
    finally:
        db.close()


def list_tasks(
    db: Session,
    actor: ActorContext,
    *,
    spu_id: str | None = None,
    store_id: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(MediaGenTask)
    if spu_id:
        spu = _resolve_spu_or_none(db, spu_id)
        if spu is None:
            return page_result([], max(1, page or 1), min(100, max(1, page_size or 20)), 0)
        query = query.filter(MediaGenTask.spu_id == spu.id)
    if store_id:
        ensure_site_access(actor, store_id)
        query = query.filter(MediaGenTask.store_id == store_id)
    elif actor.site_ids is not None:
        query = query.filter(
            or_(MediaGenTask.store_id.is_(None), MediaGenTask.store_id.in_(list(actor.site_ids)))
        )
    if status:
        statuses = [s.strip() for s in status.split(",") if s.strip()]
        if statuses:
            query = query.filter(MediaGenTask.status.in_(statuses))

    page = max(1, page or 1)
    page_size = min(100, max(1, page_size or 20))
    total = query.count()
    rows = (
        query.order_by(MediaGenTask.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return page_result([task_to_dict(db, t, detail=False) for t in rows], page, page_size, total)


def get_task(db: Session, actor: ActorContext, task_id: str) -> dict[str, Any]:
    actor.require("product:read")
    task = get_or_404(db, MediaGenTask, task_id, "PRODUCT_MEDIA_TASK_NOT_FOUND", "素材生成任务")
    if task.store_id:
        ensure_site_access(actor, task.store_id)
    return task_to_dict(db, task, detail=True)


def cancel_task(
    db: Session,
    actor: ActorContext,
    task_id: str,
    *,
    idempotency_key: str | None = None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:write")
    task = get_or_404(db, MediaGenTask, task_id, "PRODUCT_MEDIA_TASK_NOT_FOUND", "素材生成任务")
    if task.store_id:
        ensure_site_access(actor, task.store_id)

    if task.status in ("succeeded", "partially_succeeded", "failed", "cancelled"):
        return task_to_dict(db, task, detail=True)

    task.status = "cancelled"
    task.finished_at = utcnow()
    candidates = (
        db.query(MediaGenCandidate)
        .filter(MediaGenCandidate.task_id == task.id)
        .all()
    )
    for candidate in candidates:
        if candidate.status in ("pending", "generated"):
            candidate.status = "expired"
            candidate.updated_at = utcnow()

    add_timeline(
        db,
        "media_task",
        task.id,
        "media.cancelled",
        "取消素材生成任务",
        actor,
        store_id=task.store_id,
        payload={"task_id": task.id},
    )
    _emit_task_finished(db, task, "cancelled")
    db.commit()
    db.refresh(task)
    return task_to_dict(db, task, detail=True)


def delete_task(db: Session, actor: ActorContext, task_id: str) -> None:
    actor.require("product:write")
    task = get_or_404(db, MediaGenTask, task_id, "PRODUCT_MEDIA_TASK_NOT_FOUND", "素材生成任务")
    if task.store_id:
        ensure_site_access(actor, task.store_id)
    if task.status not in ("cancelled", "failed"):
        raise business_error("PRODUCT_MEDIA_INVALID_STATE", "仅已取消或失败的任务可删除")
    db.query(MediaGenCandidate).filter(MediaGenCandidate.task_id == task.id).delete(synchronize_session=False)
    db.delete(task)
    db.commit()


def retry_candidate(db: Session, actor: ActorContext, candidate_id: str) -> dict[str, Any]:
    actor.require("product:write")
    candidate = get_or_404(db, MediaGenCandidate, candidate_id, "PRODUCT_MEDIA_CANDIDATE_NOT_FOUND", "素材候选")
    task = db.get(MediaGenTask, candidate.task_id)
    if task is None:
        raise not_found("PRODUCT_MEDIA_TASK_NOT_FOUND", "素材生成任务不存在")
    if task.store_id:
        ensure_site_access(actor, task.store_id)
    if candidate.status not in ("failed", "expired"):
        raise business_error("PRODUCT_MEDIA_INVALID_STATE", "仅失败或过期的候选可重试")

    candidate.retry_count = int(candidate.retry_count or 0) + 1
    resolution = int((task.params or {}).get("resolution") or 1536)
    suffix = f"-r{candidate.retry_count}"
    candidate.status = "generated"
    candidate.compliance_status = "passed"
    candidate.compliance_issues = []
    candidate.object_ref = f"s3://media/candidates/{task.id}/{candidate.seq}{suffix}.png"
    candidate.thumbnail_ref = f"s3://media/candidates/{task.id}/{candidate.seq}{suffix}-thumb.jpg"
    candidate.width = resolution
    candidate.height = resolution
    candidate.mime_type = "image/png"
    candidate.size_bytes = 524288
    candidate.error_code = None
    candidate.error_message = None
    candidate.duration_ms = 1200
    candidate.updated_at = utcnow()

    add_timeline(
        db,
        "media_task",
        task.id,
        "media.candidate_retried",
        f"重试候选 #{candidate.seq}",
        actor,
        store_id=task.store_id,
        payload={"candidate_id": candidate.id, "seq": candidate.seq, "retry_count": candidate.retry_count},
    )
    db.commit()
    db.refresh(candidate)
    return candidate_to_dict(candidate)


def reject_candidate(
    db: Session,
    actor: ActorContext,
    candidate_id: str,
    payload: Any | None = None,
) -> dict[str, Any]:
    actor.require("product:write")
    candidate = get_or_404(db, MediaGenCandidate, candidate_id, "PRODUCT_MEDIA_CANDIDATE_NOT_FOUND", "素材候选")
    task = db.get(MediaGenTask, candidate.task_id)
    if task is None:
        raise not_found("PRODUCT_MEDIA_TASK_NOT_FOUND", "素材生成任务不存在")
    if task.store_id:
        ensure_site_access(actor, task.store_id)
    if candidate.status == "selected":
        raise business_error("PRODUCT_MEDIA_INVALID_STATE", "已选用的候选不可弃用")
    if candidate.status == "rejected":
        return candidate_to_dict(candidate)

    candidate.status = "rejected"
    candidate.updated_at = utcnow()
    add_timeline(
        db,
        "media_task",
        task.id,
        "media.candidate_rejected",
        f"弃用候选 #{candidate.seq}",
        actor,
        store_id=task.store_id,
        payload={"candidate_id": candidate.id, "reason": getattr(payload, "reason", None)},
    )
    db.commit()
    db.refresh(candidate)
    return candidate_to_dict(candidate)


def select_candidate(
    db: Session,
    actor: ActorContext,
    candidate_id: str,
    payload: MediaSelectRequest,
    *,
    idempotency_key: str | None = None,
    agent_run_id: str | None = None,
) -> dict[str, Any]:
    actor.require("product:asset_select")
    candidate = get_or_404(db, MediaGenCandidate, candidate_id, "PRODUCT_MEDIA_CANDIDATE_NOT_FOUND", "素材候选")
    task = db.get(MediaGenTask, candidate.task_id)
    if task is None:
        raise not_found("PRODUCT_MEDIA_TASK_NOT_FOUND", "素材生成任务不存在")

    target_store_id = payload.store_id or task.store_id
    if target_store_id:
        ensure_site_access(actor, target_store_id)
    if task.store_id:
        ensure_site_access(actor, task.store_id)

    if candidate.selected_asset_id:
        asset = db.get(Asset, candidate.selected_asset_id)
        if asset is not None:
            return {"candidate": candidate_to_dict(candidate), "asset": _asset_dict(asset)}

    if candidate.status != "generated" or candidate.compliance_status != "passed":
        raise business_error("PRODUCT_ASSET_NOT_USABLE", "候选未生成或合规未通过，不可选用")

    spu_id = payload.spu_id or task.spu_id
    if not spu_id:
        raise business_error("PRODUCT_MEDIA_SPU_REQUIRED", "未选择关联商品")
    spu = _resolve_spu_or_none(db, spu_id)
    if spu is None:
        raise not_found("PRODUCT_PRODUCT_NOT_FOUND", "商品不存在")

    mime_type = candidate.mime_type or "image/png"
    size_bytes = int(candidate.size_bytes or 0)
    file_id = platform_stub.register_generated(
        candidate.object_ref or "",
        mime_type=mime_type,
        size_bytes=size_bytes,
        idempotency_key=f"product.media_gen:{candidate.id}",
    )

    code = next_code(db, Asset.code, "AST-", start=1001, pad=4)
    params = task.params or {}
    asset = Asset(
        id=new_id(),
        code=code,
        asset_type=params.get("asset_type") or "image",
        source="media_gen",
        file_id=file_id,
        object_ref=candidate.object_ref or "",
        thumbnail_ref=candidate.thumbnail_ref,
        mime_type=mime_type,
        size_bytes=size_bytes,
        width=candidate.width,
        height=candidate.height,
        duration_ms=candidate.duration_ms,
        store_id=target_store_id,
        compliance_status="passed",
        compliance_issues=[],
        usage_scope={
            "task_id": task.id,
            "candidate_id": candidate.id,
            "workflow_template": task.workflow_template,
            "workflow_version": task.workflow_version,
            "params": params,
            "reference_images": list(task.reference_images or []),
        },
        status="active",
        created_by=actor.user_id,
        updated_by=actor.user_id,
        created_at=utcnow(),
        updated_at=utcnow(),
        version=1,
    )
    db.add(asset)
    db.flush()

    role = payload.role or "scene"
    exists = (
        db.query(ProductAsset)
        .filter(
            ProductAsset.spu_id == spu.id,
            ProductAsset.asset_id == asset.id,
            ProductAsset.role == role,
        )
        .first()
    )
    if exists is None:
        db.add(
            ProductAsset(
                id=new_id(),
                spu_id=spu.id,
                asset_id=asset.id,
                role=role,
                sort=0,
            )
        )

    candidate.status = "selected"
    candidate.selected_asset_id = asset.id
    candidate.selected_by = actor.user_id
    candidate.selected_at = utcnow()
    candidate.updated_at = utcnow()

    add_timeline(
        db,
        "media_task",
        task.id,
        "media.candidate_selected",
        f"选用候选 #{candidate.seq} 生成素材 {asset.code}",
        actor,
        store_id=target_store_id,
        payload={"candidate_id": candidate.id, "asset_id": asset.id, "spu_id": spu.id},
    )
    add_timeline(
        db,
        "asset",
        asset.id,
        "asset.created",
        f"素材入库 {asset.code}",
        actor,
        store_id=target_store_id,
        payload={"asset_id": asset.id, "candidate_id": candidate.id, "task_id": task.id, "spu_id": spu.id},
    )
    emit_event(
        db,
        "product.assets.selected",
        "asset",
        asset.id,
        {
            "asset_id": asset.id,
            "candidate_id": candidate.id,
            "task_id": task.id,
            "spu_id": spu.id,
            "store_id": target_store_id,
            "agent_run_id": agent_run_id or actor.agent_run_id,
        },
        actor=actor,
        store_id=target_store_id,
        idempotency_key=f"assets.selected:{asset.id}",
    )
    db.commit()
    db.refresh(asset)
    db.refresh(candidate)
    return {"candidate": candidate_to_dict(candidate), "asset": _asset_dict(asset)}


def ai_suggest(db: Session, actor: ActorContext, payload: MediaSuggestRequest) -> dict[str, Any]:
    actor.require("product:read")
    if payload.store_id:
        ensure_site_access(actor, payload.store_id)
    spu = _resolve_spu_or_none(db, payload.spu_id)
    if spu is None:
        raise business_error("PRODUCT_MEDIA_SPU_REQUIRED", "未选择关联商品")
    return llm.suggest_media_params(spu, payload.current_params or None)


def list_assets(
    db: Session,
    actor: ActorContext,
    *,
    store_id: str | None = None,
    asset_type: str | None = None,
    source: str | None = None,
    spu_id: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    actor.require("product:read")
    query = db.query(Asset)
    if store_id:
        ensure_site_access(actor, store_id)
        query = query.filter(Asset.store_id == store_id)
    elif actor.site_ids is not None:
        query = query.filter(or_(Asset.store_id.is_(None), Asset.store_id.in_(list(actor.site_ids))))
    if asset_type:
        query = query.filter(Asset.asset_type == asset_type)
    if source:
        query = query.filter(Asset.source == source)
    if status:
        statuses = [s.strip() for s in status.split(",") if s.strip()]
        if statuses:
            query = query.filter(Asset.status.in_(statuses))
    if spu_id:
        spu = _resolve_spu_or_none(db, spu_id)
        if spu is None:
            page = max(1, page or 1)
            page_size = min(100, max(1, page_size or 20))
            return page_result([], page, page_size, 0)
        asset_ids = db.query(ProductAsset.asset_id).filter(ProductAsset.spu_id == spu.id)
        query = query.filter(Asset.id.in_(asset_ids))

    page = max(1, page or 1)
    page_size = min(100, max(1, page_size or 20))
    total = query.count()
    rows = (
        query.order_by(Asset.created_at.desc(), Asset.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return page_result([_asset_dict(a) for a in rows], page, page_size, total)


def register_asset(
    db: Session,
    actor: ActorContext,
    payload: AssetRegisterRequest,
) -> dict[str, Any]:
    actor.require("product:write")
    if payload.store_id:
        ensure_site_access(actor, payload.store_id)

    spu: Spu | None = None
    if payload.spu_id:
        spu = _resolve_spu_or_none(db, payload.spu_id)
        if spu is None:
            raise not_found("PRODUCT_PRODUCT_NOT_FOUND", "商品不存在")

    code = next_code(db, Asset.code, "AST-", start=1001, pad=4)
    asset = Asset(
        id=new_id(),
        code=code,
        asset_type=payload.asset_type,
        source="manual_upload",
        file_id=payload.file_id,
        object_ref=payload.object_ref or f"platform://files/{payload.file_id}",
        thumbnail_ref=payload.thumbnail_ref,
        mime_type=payload.mime_type,
        size_bytes=payload.size_bytes,
        width=payload.width,
        height=payload.height,
        store_id=payload.store_id,
        compliance_status=payload.compliance_status,
        compliance_issues=[],
        usage_scope=payload.usage_scope or {},
        status="active",
        created_by=actor.user_id,
        updated_by=actor.user_id,
        created_at=utcnow(),
        updated_at=utcnow(),
        version=1,
    )
    db.add(asset)
    db.flush()

    if spu is not None:
        role = payload.role or "detail"
        exists = (
            db.query(ProductAsset)
            .filter(
                ProductAsset.spu_id == spu.id,
                ProductAsset.asset_id == asset.id,
                ProductAsset.role == role,
            )
            .first()
        )
        if exists is None:
            db.add(
                ProductAsset(
                    id=new_id(),
                    spu_id=spu.id,
                    sku_id=payload.sku_id,
                    asset_id=asset.id,
                    role=role,
                    sort=0,
                )
            )

    add_timeline(
        db,
        "asset",
        asset.id,
        "asset.created",
        f"注册上传素材 {asset.code}",
        actor,
        store_id=payload.store_id,
        payload={"asset_id": asset.id, "file_id": payload.file_id, "spu_id": spu.id if spu else None},
    )
    db.commit()
    db.refresh(asset)
    return _asset_dict(asset)


def patch_asset(
    db: Session,
    actor: ActorContext,
    asset_id: str,
    payload: AssetPatch,
) -> dict[str, Any]:
    actor.require("product:write")
    asset = get_or_404(db, Asset, asset_id, "PRODUCT_ASSET_NOT_FOUND", "素材")
    if asset.store_id:
        ensure_site_access(actor, asset.store_id)
    if payload.version is not None and payload.version != asset.version:
        raise conflict("VERSION_CONFLICT", "素材版本冲突")

    if payload.status is not None:
        asset.status = payload.status
    if payload.usage_scope is not None:
        asset.usage_scope = payload.usage_scope
    asset.version = (asset.version or 1) + 1
    asset.updated_by = actor.user_id
    asset.updated_at = utcnow()

    add_timeline(
        db,
        "asset",
        asset.id,
        "asset.updated",
        f"更新素材 {asset.code}",
        actor,
        store_id=asset.store_id,
        payload={"status": asset.status, "version": asset.version},
    )
    db.commit()
    db.refresh(asset)
    return _asset_dict(asset)


__all__ = [
    "draft_to_dict",
    "candidate_to_dict",
    "task_to_dict",
    "validate_params",
    "list_drafts",
    "create_draft",
    "get_draft",
    "create_task",
    "process_task",
    "list_tasks",
    "get_task",
    "cancel_task",
    "delete_task",
    "retry_candidate",
    "reject_candidate",
    "select_candidate",
    "ai_suggest",
    "list_assets",
    "register_asset",
    "patch_asset",
]
