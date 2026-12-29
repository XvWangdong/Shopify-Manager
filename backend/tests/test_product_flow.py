from __future__ import annotations

import uuid
from decimal import Decimal

from app.adapters.platform import platform_stub
from app.database import SessionLocal
from app.models import OutboxEvent
from app.services import listing as listing_service

API = "/api/v1/product"
DD_INPUTS = {
    "product_cost": "6.8",
    "logistics_cost": "2.1",
    "sale_price": "21.99",
    "target_roas": "3.2",
    "platform_fee_pct": "0.03",
    "refund_rate_pct": "0.02",
}


def _assert_dec_close(value, expected, tolerance="0.0002"):
    assert isinstance(value, str), f"expected decimal string, got {value!r}"
    assert abs(Decimal(value) - Decimal(str(expected))) <= Decimal(str(tolerance)), (
        value,
        expected,
    )


def _manual_upload(client, *, sku_code="SKU-TEST-001", name="Test Product", reason="测试上传"):
    resp = client.post(
        f"{API}/products/manual-uploads",
        json={
            "name": name,
            "category": "Home",
            "brand": "OwnBrand",
            "supplier": "OwnFactory",
            "sku_code": sku_code,
            "cost_price": "6.80",
            "suggested_price": "19.99",
            "core_selling_points": ["lightweight", "durable"],
            "reason": reason,
            "files": [{"file_id": "file-cover-1", "role": "cover"}],
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


def _put_seo(client, store_id, store_code, site_name, compliance_words=None):
    resp = client.put(
        f"{API}/sites/{store_id}/seo",
        json={
            "store_code": store_code,
            "locale": "en-US",
            "site_name": site_name,
            "title_template": "{product} | {site}",
            "description_template": "{product} available at {site}",
            "keywords": ["test", "product"],
            "compliance_words": compliance_words or ["forbiddenword"],
            "default_aspect_ratio": "1:1",
            "timezone": "UTC",
            "status": "active",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def _generate_content(client, spu_id, store_id):
    resp = client.post(
        f"{API}/products/{spu_id}/contents",
        json={"store_id": store_id},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


def _publish_content(client, content_id, version=None, confirmed=True):
    body = {"confirmed": confirmed}
    if version is not None:
        body["version"] = version
    return client.post(f"{API}/contents/{content_id}/actions/publish", json=body)


def _register_asset(client, spu_id, store_id="store-s01", file_id="file-asset-1"):
    resp = client.post(
        f"{API}/assets",
        json={
            "file_id": file_id,
            "asset_type": "image",
            "store_id": store_id,
            "role": "main",
            "spu_id": spu_id,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["data"]


def _prepare_listing_ready(client, stores=("store-s01",)):
    sku = f"SKU-{uuid.uuid4().hex[:8]}"
    uploaded = _manual_upload(client, sku_code=sku, name="Listing Ready Product")
    spu_id = uploaded["spu"]["id"]
    asset = _register_asset(client, spu_id, store_id="store-s01")
    contents = {}
    for store_id in stores:
        suffix = store_id.rsplit("-", 1)[-1].upper()
        _put_seo(client, store_id, suffix, f"{suffix} Store")
        draft = _generate_content(client, spu_id, store_id)
        published = _publish_content(client, draft["id"], draft["version"])
        assert published.status_code == 200, published.text
        contents[store_id] = published.json()["data"]
    return {"spu_id": spu_id, "asset": asset, "contents": contents, "sku_code": sku}


def _seed_candidates(client, keyword="protein powder"):
    resp = client.post(
        f"{API}/crawl-tasks",
        headers={"Idempotency-Key": f"seed-{keyword}"},
        json={
            "source_type": "meta_ad_library",
            "query": {"keyword": keyword},
            "max_items": 10,
        },
    )
    assert resp.status_code == 202, resp.text
    task_id = resp.json()["data"]["task_id"]
    preview = client.get(f"{API}/crawl-tasks/{task_id}/preview").json()["data"]["items"]
    resp = client.post(
        f"{API}/crawl-tasks/{task_id}/actions/confirm",
        json={"preview_item_ids": [item["id"] for item in preview]},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["candidates"]


def _start_dd(client, candidate_id):
    resp = client.post(f"{API}/due-diligences", json={"candidate_id": candidate_id})
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]


def _fill_and_submit_dd(client, candidate_id, *, conclusion="shelvable", inputs=None):
    dd = _start_dd(client, candidate_id)
    resp = client.patch(
        f"{API}/due-diligences/{dd['id']}",
        json={**(inputs or DD_INPUTS), "ops_suggestion": {"conclusion": conclusion}},
    )
    assert resp.status_code == 200, resp.text
    if conclusion == "shelvable":
        draft = client.post(
            f"{API}/due-diligences/{dd['id']}/actions/save-draft",
            json={"ops_suggestion": {"conclusion": conclusion}},
        )
        assert draft.status_code == 200, draft.text
    resp = client.post(f"{API}/due-diligences/{dd['id']}/actions/submit", json={})
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "pending_confirm"
    return resp.json()["data"]


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "product"}


def test_crawl_preview_confirm_dedupe_and_idempotency(client):
    headers = {"Idempotency-Key": "crawl-task-1"}
    resp = client.post(
        f"{API}/crawl-tasks",
        headers=headers,
        json={
            "source_type": "meta_ad_library",
            "query": {"keyword": "protein powder"},
            "max_items": 10,
        },
    )
    assert resp.status_code == 202, resp.text
    task_data = resp.json()["data"]
    task_id = task_data["task_id"]
    assert task_data["poll_url"].endswith(task_id)

    detail = client.get(f"{API}/crawl-tasks/{task_id}").json()["data"]
    assert detail["stage"] == "awaiting_confirm"
    assert detail["status"] == "running"

    preview = client.get(f"{API}/crawl-tasks/{task_id}/preview").json()["data"]
    assert preview["total"] == 4
    items = preview["items"]
    low = [item for item in items if item["decision"] == "needs_review"]
    assert len(low) == 1
    assert Decimal(low[0]["confidence"]) == Decimal("0.62")

    resp = client.post(
        f"{API}/crawl-tasks/{task_id}/actions/confirm",
        json={"preview_item_ids": [item["id"] for item in items]},
    )
    assert resp.status_code == 200, resp.text
    confirmed = resp.json()["data"]
    assert confirmed["status"] == "succeeded"
    assert confirmed["stage"] == "completed"
    assert confirmed["imported_count"] == 3
    assert confirmed["needs_review_count"] == 1
    assert len(confirmed["candidates"]) == 4

    candidates = client.get(f"{API}/candidates").json()["data"]
    assert candidates["total"] == 4
    statuses = sorted(item["status"] for item in candidates["items"])
    assert statuses == ["needs_review", "pending", "pending", "pending"]

    replay = client.post(
        f"{API}/crawl-tasks/{task_id}/actions/confirm",
        json={"preview_item_ids": [item["id"] for item in items]},
    )
    assert replay.status_code == 200
    assert replay.json()["data"]["imported_count"] == 3
    assert len(replay.json()["data"]["candidates"]) == 4

    # 同一查询再次抓取：全部命中已有候选，预览标记 duplicate/skip
    resp2 = client.post(
        f"{API}/crawl-tasks",
        headers={"Idempotency-Key": "crawl-task-2"},
        json={
            "source_type": "meta_ad_library",
            "query": {"keyword": "protein powder"},
            "max_items": 10,
        },
    )
    assert resp2.status_code == 202
    task2_id = resp2.json()["data"]["task_id"]
    preview2 = client.get(f"{API}/crawl-tasks/{task2_id}/preview").json()["data"]
    assert preview2["total"] == 4
    assert all(item["dedupe_status"] == "duplicate" for item in preview2["items"])
    assert all(item["decision"] == "skip" for item in preview2["items"])
    assert all(item["matched_candidate_id"] for item in preview2["items"])

    # 确认第二次任务不会新增候选
    resp = client.post(
        f"{API}/crawl-tasks/{task2_id}/actions/confirm",
        json={"preview_item_ids": [item["id"] for item in preview2["items"]]},
    )
    assert resp.status_code == 200
    assert resp.json()["data"]["imported_count"] == 0
    assert client.get(f"{API}/candidates").json()["data"]["total"] == 4

    # 放弃待确认预览结果
    resp_discard = client.post(
        f"{API}/crawl-tasks",
        headers={"Idempotency-Key": "crawl-task-discard"},
        json={
            "source_type": "meta_ad_library",
            "query": {"keyword": "protein powder"},
            "max_items": 10,
        },
    )
    task_discard_id = resp_discard.json()["data"]["task_id"]
    discarded = client.post(f"{API}/crawl-tasks/{task_discard_id}/actions/discard")
    assert discarded.status_code == 200
    assert discarded.json()["data"]["status"] == "cancelled"

    # 取消抓取任务
    resp3 = client.post(
        f"{API}/crawl-tasks",
        headers={"Idempotency-Key": "crawl-task-3"},
        json={"source_type": "sellersprite", "query": {"keyword": "yoga mat"}, "max_items": 5},
    )
    task3_id = resp3.json()["data"]["task_id"]
    cancelled = client.post(f"{API}/crawl-tasks/{task3_id}/actions/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["data"]["status"] == "cancelled"


def test_due_diligence_calculation_gates_and_library(client):
    candidates = _seed_candidates(client)
    dd = _start_dd(client, candidates[0]["id"])
    assert dd["status"] == "draft"

    resp = client.patch(f"{API}/due-diligences/{dd['id']}", json=DD_INPUTS)
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    _assert_dec_close(data["gross_profit"], "13.09", "0.0001")
    _assert_dec_close(data["ad_cost_per_unit"], Decimal("21.99") / Decimal("3.2"), "0.0002")
    _assert_dec_close(data["unit_net_profit"], "5.118625", "0.0002")
    _assert_dec_close(data["net_margin"], "0.232771", "0.00002")
    _assert_dec_close(data["breakeven_roas"], "1.833952", "0.002")

    resp = client.post(
        f"{API}/due-diligences/{dd['id']}/actions/save-draft",
        json={"ops_suggestion": {"conclusion": "shelvable"}},
    )
    assert resp.status_code == 200, resp.text
    draft = resp.json()["data"]
    assert draft["status"] == "draft"
    assert draft["ops_suggestion"]["conclusion"] == "shelvable"

    resp = client.post(f"{API}/due-diligences/{dd['id']}/actions/submit", json={})
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "pending_confirm"

    resp = client.post(
        f"{API}/due-diligences/{dd['id']}/actions/save-to-library",
        headers={"Idempotency-Key": "dd-save-1"},
        json={},
    )
    assert resp.status_code == 200, resp.text
    saved = resp.json()["data"]
    assert saved["due_diligence"]["status"] == "in_library"
    assert saved["spu"]["code"].startswith("SPU-")
    assert saved["spu"]["source_type"] == "dd_import"
    assert saved["spu"]["source_dd_id"] == dd["id"]
    assert len(saved["skus"]) == 1
    assert saved["skus"][0]["code"].startswith("SKU-")
    assert saved["provenance"]["source_type"] == "dd_import"
    assert saved["provenance"]["source_dd_id"] == dd["id"]
    assert saved["provenance"]["reason"]

    # 重复保存幂等返回同一 SPU
    resp_repeat = client.post(
        f"{API}/due-diligences/{dd['id']}/actions/save-to-library",
        headers={"Idempotency-Key": "dd-save-2"},
        json={},
    )
    assert resp_repeat.status_code == 200
    assert resp_repeat.json()["data"]["spu"]["id"] == saved["spu"]["id"]

    spu_id = saved["spu"]["id"]
    product = client.get(f"{API}/products/{spu_id}").json()["data"]
    assert product["provenance"]
    assert product["provenance"][0]["source_dd_id"] == dd["id"]
    assert any(sku["code"] == saved["skus"][0]["code"] for sku in product["skus"])
    prov = client.get(f"{API}/products/{spu_id}/provenance").json()["data"]
    assert prov["items"][0]["source_dd_id"] == dd["id"]

    # 未提交 / 非 shelvable / SKU 冲突 / 缺成本 均应被拒绝
    _manual_upload(client, sku_code="SKU-DUP-001", name="Existing Product")

    unsubmitted = _start_dd(client, candidates[1]["id"])
    resp = client.post(
        f"{API}/due-diligences/{unsubmitted['id']}/actions/save-to-library", json={}
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "PRODUCT_DD_NOT_COMPLETED"

    not_shelvable = _fill_and_submit_dd(
        client, candidates[2]["id"], conclusion="not_recommended"
    )
    resp = client.post(
        f"{API}/due-diligences/{not_shelvable['id']}/actions/save-to-library", json={}
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "PRODUCT_DD_NOT_SHELVABLE"

    conflict_dd = _fill_and_submit_dd(client, candidates[3]["id"], conclusion="shelvable")
    resp = client.post(
        f"{API}/due-diligences/{conflict_dd['id']}/actions/save-to-library",
        json={"skus": [{"code": "SKU-DUP-001"}]},
    )
    assert resp.status_code == 409
    assert resp.json()["code"] == "PRODUCT_SKU_DUPLICATE"

    # 缺少成本输入时 submit 拒绝；同时验证未填写成本的尽调不能提交
    candidate_for_missing = _seed_candidates(client, keyword="missing cost")[0]
    incomplete = _start_dd(client, candidate_for_missing["id"])
    resp = client.post(f"{API}/due-diligences/{incomplete['id']}/actions/submit", json={})
    assert resp.status_code == 422
    assert resp.json()["code"] == "PRODUCT_DD_COST_MISSING"


def test_manual_upload_and_provenance(client):
    resp = client.post(
        f"{API}/products/manual-uploads",
        json={
            "name": "Missing Reason Product",
            "category": "Home",
            "sku_code": "SKU-NO-REASON",
            "cost_price": "1.00",
            "suggested_price": "2.00",
        },
    )
    assert resp.status_code == 400
    body = resp.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert any(item["field"] == "reason" for item in body["details"])

    resp = client.post(
        f"{API}/products/manual-uploads",
        json={
            "name": "Empty Reason Product",
            "category": "Home",
            "sku_code": "SKU-EMPTY-REASON",
            "cost_price": "1.00",
            "suggested_price": "2.00",
            "reason": "   ",
        },
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == "VALIDATION_ERROR"

    uploaded = _manual_upload(
        client, sku_code="SKU-OWN-001", name="自主研发新品 A", reason="自主研发，免尽调直传"
    )
    spu = uploaded["spu"]
    assert spu["source_type"] == "manual_upload"
    assert uploaded["skus"][0]["code"] == "SKU-OWN-001"
    assert uploaded["provenance"]["reason"] == "自主研发，免尽调直传"
    assert uploaded["provenance"]["source_type"] == "manual_upload"

    duplicate = client.post(
        f"{API}/products/manual-uploads",
        json={
            "name": "Duplicate SKU Product",
            "category": "Home",
            "sku_code": "SKU-OWN-001",
            "cost_price": "1.00",
            "suggested_price": "2.00",
            "reason": "duplicate",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["code"] == "PRODUCT_SKU_DUPLICATE"

    detail = client.get(f"{API}/products/{spu['id']}").json()["data"]
    assert detail["provenance"]
    assert detail["provenance"][0]["reason"] == "自主研发，免尽调直传"
    assert detail["skus"][0]["code"] == "SKU-OWN-001"

    prov = client.get(f"{API}/products/{spu['id']}/provenance").json()["data"]
    assert len(prov["items"]) == 1
    assert prov["items"][0]["uploaded_by"] == spu["created_by"]


def test_content_generation_edit_check_publish_and_archive(client):
    uploaded = _manual_upload(client, sku_code="SKU-CONTENT-001", name="Content Product")
    spu_id = uploaded["spu"]["id"]

    seo = _put_seo(client, "store-s01", "S01", "S01 Store")
    assert seo["store_id"] == "store-s01"
    assert seo["store_code"] == "S01"

    draft = _generate_content(client, spu_id, "store-s01")
    content_id = draft["id"]
    assert draft["status"] == "generated"
    assert draft["revision"] == 1
    assert draft["checks"]["seo"]["status"] == "passed"
    assert draft["checks"]["compliance"]["status"] == "passed"

    resp = client.patch(
        f"{API}/contents/{content_id}",
        json={"title": "Edited Content Title", "version": draft["version"]},
    )
    assert resp.status_code == 200, resp.text
    edited = resp.json()["data"]
    assert edited["status"] == "draft"
    assert edited["checks"] is None
    assert edited["version"] == draft["version"] + 1

    resp = client.post(f"{API}/contents/{content_id}/actions/check")
    assert resp.status_code == 200, resp.text
    checked = resp.json()["data"]
    assert checked["checks"]["seo"]["status"] == "passed"
    assert checked["checks"]["compliance"]["status"] == "passed"
    assert checked["content"]["status"] == "generated"

    unconfirmed = _publish_content(client, content_id, checked["content"]["version"], confirmed=False)
    assert unconfirmed.status_code == 422
    assert unconfirmed.json()["code"] == "PRODUCT_CONTENT_CONFIRM_REQUIRED"

    published = _publish_content(client, content_id, checked["content"]["version"], confirmed=True)
    assert published.status_code == 200, published.text
    assert published.json()["data"]["status"] == "published"

    second = _generate_content(client, spu_id, "store-s01")
    assert second["revision"] == 2
    second_published = _publish_content(client, second["id"], second["version"], confirmed=True)
    assert second_published.status_code == 200
    assert second_published.json()["data"]["status"] == "published"

    old = client.get(f"{API}/contents/{content_id}").json()["data"]
    assert old["status"] == "archived"


def test_content_compliance_failure_blocks_publish(client):
    uploaded = _manual_upload(client, sku_code="SKU-CONTENT-002", name="Forbidden Product")
    spu_id = uploaded["spu"]["id"]
    _put_seo(client, "store-s01", "S01", "S01 Store", compliance_words=["Forbidden Product"])

    draft = _generate_content(client, spu_id, "store-s01")
    assert draft["status"] == "compliance_failed"
    assert draft["checks"]["compliance"]["status"] == "failed"

    resp = _publish_content(client, draft["id"], draft["version"], confirmed=True)
    assert resp.status_code == 422
    assert resp.json()["code"] == "PRODUCT_CONTENT_COMPLIANCE_FAILED"


def test_media_generation_select_and_validation(client):
    uploaded = _manual_upload(client, sku_code="SKU-MEDIA-001", name="Media Product")
    spu_id = uploaded["spu"]["id"]
    asset = _register_asset(client, spu_id, store_id="store-s01", file_id="file-media-001")
    assert asset["code"].startswith("AST-")
    assert asset["store_id"] == "store-s01"

    payload = {
        "spu_id": spu_id,
        "store_id": "store-s01",
        "reference_images": [{"asset_id": asset["id"], "role": "main", "is_primary": True}],
        "count": 2,
        "background_type": "solid",
        "background_color": "#FFFFFF",
    }
    resp = client.post(
        f"{API}/media-gen/tasks", headers={"Idempotency-Key": "media-task-1"}, json=payload
    )
    assert resp.status_code == 202, resp.text
    task_id = resp.json()["data"]["task_id"]

    task = client.get(f"{API}/media-gen/tasks/{task_id}").json()["data"]
    assert task["status"] == "succeeded"
    assert task["candidate_count"] == 2
    assert task["succeeded_count"] == 2
    assert len(task["candidates"]) == 2
    assert all(c["compliance_status"] == "passed" for c in task["candidates"])
    assert all(isinstance(c["seed"], int) and 0 <= c["seed"] <= 2147483647 for c in task["candidates"])

    candidate_id = task["candidates"][0]["id"]
    resp = client.post(
        f"{API}/media-gen/candidates/{candidate_id}/actions/select",
        json={"spu_id": spu_id},
    )
    assert resp.status_code == 200, resp.text
    selected = resp.json()["data"]
    assert selected["candidate"]["status"] == "selected"
    assert selected["candidate"]["selected_asset_id"] == selected["asset"]["id"]
    assert selected["asset"]["code"].startswith("AST-")
    assert selected["asset"]["source"] == "media_gen"

    repeated = client.post(
        f"{API}/media-gen/candidates/{candidate_id}/actions/select",
        json={"spu_id": spu_id},
    )
    assert repeated.status_code == 200
    assert repeated.json()["data"]["asset"]["id"] == selected["asset"]["id"]

    resp = client.post(
        f"{API}/media-gen/tasks",
        json={"reference_images": [], "count": 2},
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "PRODUCT_MEDIA_SPU_REQUIRED"

    resp = client.post(
        f"{API}/media-gen/tasks",
        json={"spu_id": spu_id, "reference_images": [], "count": 2},
    )
    assert resp.status_code == 422
    assert resp.json()["code"] == "PRODUCT_MEDIA_REF_IMAGE_REQUIRED"

    invalid_count = {**payload, "count": 9}
    resp = client.post(f"{API}/media-gen/tasks", json=invalid_count)
    assert resp.status_code == 400
    assert resp.json()["code"] == "VALIDATION_ERROR"

    invalid_color = {**payload, "background_type": "solid", "background_color": "#ZZZZZZ"}
    resp = client.post(f"{API}/media-gen/tasks", json=invalid_color)
    assert resp.status_code == 400
    assert resp.json()["code"] == "VALIDATION_ERROR"


def test_listing_single_publish_and_idempotency(client):
    ready = _prepare_listing_ready(client, stores=("store-s01",))
    spu_id = ready["spu_id"]
    headers = {"Idempotency-Key": "listing-single-1"}
    resp = client.post(
        f"{API}/listings/publish",
        headers=headers,
        json={"spu_id": spu_id, "store_id": "store-s01", "mode": "publish"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert len(data["results"]) == 1
    result = data["results"][0]
    assert result["status"] == "queued"
    listing_id = result["listing_id"]
    record_id = result["record_id"]

    detail = client.get(f"{API}/listings/{listing_id}").json()["data"]
    assert detail["status"] == "published"
    assert detail["previous_status"] == "not_published"
    assert detail["platform_product_id"].startswith("gid://shopify/Product/")
    assert len(detail["records"]) == 1
    assert detail["records"][0]["status"] == "succeeded"

    matrix = client.get(f"{API}/listings", params={"spu_ids": spu_id}).json()["data"]
    assert matrix["total"] == 1
    assert matrix["items"][0]["spu"]["id"] == spu_id
    assert matrix["items"][0]["listings"][0]["status"] == "published"

    replay = client.post(
        f"{API}/listings/publish",
        headers=headers,
        json={"spu_id": spu_id, "store_id": "store-s01", "mode": "publish"},
    )
    assert replay.status_code == 200
    replay_result = replay.json()["data"]["results"][0]
    assert replay_result["listing_id"] == listing_id
    assert replay_result["record_id"] == record_id
    records = client.get(f"{API}/listings/{listing_id}/records").json()["data"]
    assert records["total"] == 1


def test_listing_batch_approval_approve_and_reject(client):
    ready = _prepare_listing_ready(client, stores=("store-s01", "store-s02"))
    spu_id = ready["spu_id"]
    resp = client.post(
        f"{API}/listings/publish",
        headers={"Idempotency-Key": "listing-batch-1"},
        json={
            "spu_id": spu_id,
            "items": [{"store_id": "store-s01"}, {"store_id": "store-s02"}],
            "mode": "publish",
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    results = data["results"]
    assert len(results) == 2
    assert all(item["status"] == "awaiting_approval" for item in results)
    assert all(item["approval_id"] for item in results)
    assert len(data["approval_ids"]) == 2

    s01_result = next(item for item in results if item["store_id"] == "store-s01")
    s02_result = next(item for item in results if item["store_id"] == "store-s02")

    pending = client.get(f"{API}/listings/{s01_result['listing_id']}").json()["data"]
    assert pending["status"] == "awaiting_approval"
    assert pending["previous_status"] == "not_published"

    approved = client.post(
        f"/api/v1/platform/approvals/{s01_result['approval_id']}/actions/approve",
        json={},
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["data"]["status"] == "approved"
    published = client.get(f"{API}/listings/{s01_result['listing_id']}").json()["data"]
    assert published["status"] == "published"
    assert published["platform_product_id"]

    rejected = client.post(
        f"/api/v1/platform/approvals/{s02_result['approval_id']}/actions/reject",
        json={"note": "not ready"},
    )
    assert rejected.status_code == 200, rejected.text
    assert rejected.json()["data"]["status"] == "rejected"
    restored = client.get(f"{API}/listings/{s02_result['listing_id']}").json()["data"]
    assert restored["status"] == "not_published"
    assert restored["previous_status"] == "not_published"
    assert restored["failure_code"] == "APPROVAL_REJECTED"
    assert restored["records"][0]["status"] == "failed"


def test_listing_approval_worker_processes_without_in_memory_approval(client):
    ready = _prepare_listing_ready(client, stores=("store-s01", "store-s02"))
    resp = client.post(
        f"{API}/listings/publish",
        headers={"Idempotency-Key": "listing-worker-1"},
        json={
            "spu_id": ready["spu_id"],
            "items": [{"store_id": "store-s01"}, {"store_id": "store-s02"}],
            "mode": "publish",
        },
    )
    assert resp.status_code == 200, resp.text
    result = resp.json()["data"]["results"][0]
    assert result["status"] == "awaiting_approval"

    with SessionLocal() as db:
        decision = listing_service.handle_approval_decision(
            db,
            result["approval_id"],
            "approve",
            event_id=f"test:{result['approval_id']}:approve",
        )
        assert decision["status"] == "approve"

    platform_stub.reset()
    listing_service.process_record(result["record_id"])

    detail = client.get(f"{API}/listings/{result['listing_id']}").json()["data"]
    assert detail["status"] == "published"
    assert detail["platform_product_id"]


def test_listing_agent_publish_requires_approval(client, agent_headers):
    ready = _prepare_listing_ready(client, stores=("store-s01",))
    headers = {**agent_headers, "Idempotency-Key": "listing-agent-1"}
    resp = client.post(
        f"{API}/listings/publish",
        headers=headers,
        json={"spu_id": ready["spu_id"], "store_id": "store-s01"},
    )
    assert resp.status_code == 200, resp.text
    result = resp.json()["data"]["results"][0]
    assert result["status"] == "awaiting_approval"
    approval_id = result["approval_id"]

    approved = client.post(
        f"/api/v1/platform/approvals/{approval_id}/actions/approve", json={}
    )
    assert approved.status_code == 200
    detail = client.get(f"{API}/listings/{result['listing_id']}").json()["data"]
    assert detail["status"] == "published"


def test_listing_retry_and_unpublish(client):
    ready = _prepare_listing_ready(client, stores=("store-s01",))
    spu_id = ready["spu_id"]
    original_upsert = platform_stub.upsert_shopify_product

    def _boom(*args, **kwargs):
        raise RuntimeError("simulated shopify outage")

    platform_stub.upsert_shopify_product = _boom
    try:
        resp = client.post(
            f"{API}/listings/publish",
            headers={"Idempotency-Key": "listing-fail-1"},
            json={"spu_id": spu_id, "store_id": "store-s01"},
        )
    finally:
        platform_stub.upsert_shopify_product = original_upsert
    assert resp.status_code == 200, resp.text
    listing_id = resp.json()["data"]["results"][0]["listing_id"]
    failed = client.get(f"{API}/listings/{listing_id}").json()["data"]
    assert failed["status"] == "failed"
    assert failed["failure_code"] == "PRODUCT_LISTING_PUBLISH_FAILED"
    assert failed["records"][0]["status"] == "failed"

    retry = client.post(
        f"{API}/listings/{listing_id}/actions/retry",
        headers={"Idempotency-Key": "listing-retry-1"},
        json={"reason": "retry after outage"},
    )
    assert retry.status_code == 200, retry.text
    retry_record = retry.json()["data"]["record"]
    assert retry_record["status"] == "queued"
    retried = client.get(f"{API}/listings/{listing_id}").json()["data"]
    assert retried["status"] == "published"
    assert len(retried["records"]) == 2

    need_confirm = client.post(
        f"{API}/listings/{listing_id}/actions/unpublish",
        headers={"Idempotency-Key": "listing-unpub-0"},
        json={"confirm": False, "reason": "no confirm"},
    )
    assert need_confirm.status_code == 422
    assert need_confirm.json()["code"] == "PRODUCT_LISTING_CONFIRM_REQUIRED"

    unpublish = client.post(
        f"{API}/listings/{listing_id}/actions/unpublish",
        headers={"Idempotency-Key": "listing-unpub-1"},
        json={"confirm": True, "reason": "season ended"},
    )
    assert unpublish.status_code == 200, unpublish.text
    assert unpublish.json()["data"]["record"]["status"] == "queued"
    unpublished = client.get(f"{API}/listings/{listing_id}").json()["data"]
    assert unpublished["status"] == "unpublished"
    assert any(record["action"] == "unpublish" and record["status"] == "succeeded" for record in unpublished["records"])


def test_site_scope_denied_and_outbox_events(client, other_site_headers):
    ready = _prepare_listing_ready(client, stores=("store-s01",))
    spu_id = ready["spu_id"]
    content_id = ready["contents"]["store-s01"]["id"]

    resp = client.put(
        f"{API}/sites/store-s01/seo",
        headers=other_site_headers,
        json={"store_code": "S01", "site_name": "Denied"},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "SITE_SCOPE_DENIED"

    resp = client.post(
        f"{API}/products/{spu_id}/contents",
        headers=other_site_headers,
        json={"store_id": "store-s01"},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "SITE_SCOPE_DENIED"

    resp = client.get(
        f"{API}/contents/{content_id}",
        headers=other_site_headers,
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "SITE_SCOPE_DENIED"

    resp = client.post(
        f"{API}/listings/publish",
        headers={**other_site_headers, "Idempotency-Key": "denied-listing-1"},
        json={"spu_id": spu_id, "store_id": "store-s01"},
    )
    assert resp.status_code == 403
    assert resp.json()["code"] == "SITE_SCOPE_DENIED"

    published = client.post(
        f"{API}/listings/publish",
        headers={"Idempotency-Key": "allowed-listing-1"},
        json={"spu_id": spu_id, "store_id": "store-s01"},
    )
    assert published.status_code == 200
    listing_id = published.json()["data"]["results"][0]["listing_id"]
    assert client.get(f"{API}/listings/{listing_id}").json()["data"]["status"] == "published"

    with SessionLocal() as db:
        event_types = {row.event_type for row in db.query(OutboxEvent).all()}
    assert "product.product.created" in event_types
    assert "product.content.generated" in event_types
    assert "product.content.published" in event_types
    assert "product.listing.published" in event_types
