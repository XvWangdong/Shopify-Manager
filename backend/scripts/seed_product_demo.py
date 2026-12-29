from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any

PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)

ACTOR_HEADERS = {
    "X-User-Id": "00000000-0000-0000-0000-000000000001",
    "X-Roles": "admin",
}

STORES = [
    {
        "code": "US01",
        "name": "Aurora Home US",
        "platform": "shopify",
        "primary_domain": "aurora-home.us",
        "timezone": "America/New_York",
        "currency": "USD",
        "locale": "en-US",
    },
    {
        "code": "UK01",
        "name": "Aurora Home UK",
        "platform": "shopify",
        "primary_domain": "aurora-home.co.uk",
        "timezone": "Europe/London",
        "currency": "GBP",
        "locale": "en-GB",
    },
    {
        "code": "DE01",
        "name": "Aurora Home DE",
        "platform": "shopify",
        "primary_domain": "aurora-home.de",
        "timezone": "Europe/Berlin",
        "currency": "EUR",
        "locale": "de-DE",
    },
]

SEO_BY_CODE = {
    "US01": {
        "store_code": "US01",
        "locale": "en-US",
        "site_name": "Aurora Home US",
        "primary_color": "#2f6bff",
        "default_aspect_ratio": "1:1",
        "title_template": "{product} | {site}",
        "description_template": "{product} available now at {site} with fast US shipping.",
        "keywords": ["home essentials", "kitchen organization", "aurora home"],
        "compliance_words": ["miracle cure", "best in the world", "free shipping forever"],
        "timezone": "America/New_York",
        "status": "active",
    },
    "UK01": {
        "store_code": "UK01",
        "locale": "en-GB",
        "site_name": "Aurora Home UK",
        "primary_color": "#1f8b5f",
        "default_aspect_ratio": "1:1",
        "title_template": "{product} | {site}",
        "description_template": "{product} now available at {site} with UK delivery.",
        "keywords": ["home essentials", "kitchen storage", "aurora home uk"],
        "compliance_words": ["miracle cure", "best in the world", "free shipping forever"],
        "timezone": "Europe/London",
        "status": "active",
    },
    "DE01": {
        "store_code": "DE01",
        "locale": "de-DE",
        "site_name": "Aurora Home DE",
        "primary_color": "#b3472f",
        "default_aspect_ratio": "1:1",
        "title_template": "{product} | {site}",
        "description_template": "{product} jetzt bei {site} mit schnellem Versand.",
        "keywords": ["haushaltsbedarf", "kuechenorganisation", "aurora home de"],
        "compliance_words": ["miracle cure", "best in the world", "free shipping forever"],
        "timezone": "Europe/Berlin",
        "status": "active",
    },
}


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def _decode(self, raw: bytes) -> Any:
        if not raw:
            return None
        return json.loads(raw.decode("utf-8"))

    def request(
        self,
        method: str,
        path: str,
        *,
        body: Any | None = None,
        headers: dict[str, str] | None = None,
        idempotency_key: str | None = None,
        allow_error: bool = False,
        timeout: int = 90,
    ) -> Any:
        req_headers = {"Accept": "application/json", **ACTOR_HEADERS}
        if headers:
            req_headers.update(headers)
        if idempotency_key:
            req_headers["Idempotency-Key"] = idempotency_key
        data: bytes | None = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers=req_headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.status
                payload = self._decode(response.read())
        except urllib.error.HTTPError as exc:
            status = exc.code
            payload = self._decode(exc.read())
            if allow_error:
                return {"_status": status, "payload": payload}
            raise RuntimeError(f"{method} {path} -> HTTP {status}: {payload}") from exc
        if allow_error:
            return {"_status": status, "payload": payload}
        if isinstance(payload, dict) and "code" in payload and payload.get("code") != "OK":
            raise RuntimeError(f"{method} {path} -> {payload}")
        if isinstance(payload, dict) and "data" in payload:
            return payload["data"]
        return payload

    def get(self, path: str, **kwargs: Any) -> Any:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, body: Any | None = None, **kwargs: Any) -> Any:
        return self.request("POST", path, body=body if body is not None else {}, **kwargs)

    def put(self, path: str, body: Any, **kwargs: Any) -> Any:
        return self.request("PUT", path, body=body, **kwargs)

    def patch(self, path: str, body: Any, **kwargs: Any) -> Any:
        return self.request("PATCH", path, body=body, **kwargs)

    def upload_file(
        self,
        *,
        content: bytes,
        filename: str,
        purpose: str,
        idempotency_key: str,
        is_shared: bool = True,
        content_type: str = "image/png",
    ) -> Any:
        boundary = f"----seed{uuid.uuid4().hex}"
        parts: list[bytes] = []

        def add_field(name: str, value: str) -> None:
            parts.append(
                f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode(
                    "utf-8"
                )
            )

        parts.append(
            (
                f"--{boundary}\r\n"
                f"Content-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
                f"Content-Type: {content_type}\r\n\r\n"
            ).encode("utf-8")
            + content
            + b"\r\n"
        )
        add_field("purpose", purpose)
        if is_shared:
            add_field("is_shared", "true")
        parts.append(f"--{boundary}--\r\n".encode("utf-8"))
        data = b"".join(parts)
        headers = {
            **ACTOR_HEADERS,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Idempotency-Key": idempotency_key,
        }
        request = urllib.request.Request(
            f"{self.base_url}/shared/files",
            data=data,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = self._decode(response.read())
        except urllib.error.HTTPError as exc:
            raise RuntimeError(
                f"POST /shared/files -> HTTP {exc.code}: {self._decode(exc.read())}"
            ) from exc
        if isinstance(payload, dict) and payload.get("code") != "OK":
            raise RuntimeError(f"POST /shared/files -> {payload}")
        return payload["data"]


def poll(fn, predicate, *, timeout: float = 60.0, interval: float = 0.75, label: str = "condition"):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        last = fn()
        if predicate(last):
            return last
        time.sleep(interval)
    raise RuntimeError(f"Timed out waiting for {label}; last={json.dumps(last, ensure_ascii=False)[:800]}")


def find_by_code(items: list[dict[str, Any]], key: str, value: Any) -> dict[str, Any] | None:
    for item in items:
        if item.get(key) == value:
            return item
    return None


def ensure_stores(api: ApiClient) -> dict[str, dict[str, Any]]:
    existing = api.get("/shared/stores?page_size=100")["items"]
    result: dict[str, dict[str, Any]] = {}
    for store in STORES:
        found = find_by_code(existing, "code", store["code"])
        if found is None:
            found = api.post(
                "/shared/stores",
                store,
                idempotency_key=f"seed-store-{store['code']}-v1",
            )
            print(f"[store] created {store['code']} {found['id']}")
        else:
            print(f"[store] exists {store['code']} {found['id']}")
        result[store["code"]] = found
    return result


def ensure_crawl_templates(api: ApiClient, stores: dict[str, dict[str, Any]]) -> None:
    templates = api.get("/product/crawl-templates?page_size=100")["items"]
    definitions = [
        {
            "name": "Meta 家居热销选品模板",
            "source_type": "meta_ad_library",
            "query": {"keyword": "kitchen organizer", "category": "Home & Kitchen", "country": "US"},
            "max_items": 8,
            "dedupe_scope": "candidate_pool_and_batch",
            "low_confidence_threshold": "0.8",
            "duplicate_policy": "skip",
            "target_store_id": stores["US01"]["id"],
        },
        {
            "name": "卖家精灵厨房小家电选品模板",
            "source_type": "sellersprite",
            "query": {"keyword": "portable blender", "category": "Kitchen", "marketplace": "US"},
            "max_items": 6,
            "dedupe_scope": "candidate_pool_and_batch",
            "low_confidence_threshold": "0.8",
            "duplicate_policy": "review",
            "target_store_id": stores["UK01"]["id"],
        },
    ]
    for payload in definitions:
        if any(t.get("name") == payload["name"] for t in templates):
            print(f"[template] exists {payload['name']}")
            continue
        created = api.post("/product/crawl-templates", payload)
        templates.append(created)
        print(f"[template] created {payload['name']} {created['id']}")


def run_crawl_task(
    api: ApiClient,
    *,
    key: str,
    source_type: str,
    query: dict[str, Any],
    max_items: int,
    target_store_id: str,
) -> list[dict[str, Any]]:
    created = api.post(
        "/product/crawl-tasks",
        {
            "source_type": source_type,
            "query": query,
            "max_items": max_items,
            "target_store_id": target_store_id,
        },
        idempotency_key=key,
    )
    task_id = created["task_id"]
    print(f"[crawl] task {created.get('code') or task_id} status={created.get('status')}")
    task = poll(
        lambda: api.get(f"/product/crawl-tasks/{task_id}"),
        lambda t: t.get("status") == "failed" or t.get("stage") == "completed" or t.get("stage") == "awaiting_confirm",
        timeout=90,
        label=f"crawl task {task_id}",
    )
    if task.get("status") == "failed":
        raise RuntimeError(f"Crawl task {task_id} failed: {task.get('error_code')} {task.get('error_message')}")
    if task.get("stage") == "completed":
        preview = api.get(f"/product/crawl-tasks/{task_id}/preview?page_size=100")["items"]
        confirm = api.post(
            f"/product/crawl-tasks/{task_id}/actions/confirm",
            {"preview_item_ids": [item["id"] for item in preview]},
            idempotency_key=f"{key}-confirm",
        )
        print(f"[crawl] task {task['code']} already confirmed candidates={len(confirm.get('candidates') or [])}")
        return confirm.get("candidates") or []
    preview = api.get(f"/product/crawl-tasks/{task_id}/preview?page_size=100")["items"]
    confirm = api.post(
        f"/product/crawl-tasks/{task_id}/actions/confirm",
        {"preview_item_ids": [item["id"] for item in preview]},
        idempotency_key=f"{key}-confirm",
    )
    candidates = confirm.get("candidates") or []
    print(
        f"[crawl] task {task['code']} confirmed imported={confirm.get('imported_count')} "
        f"needs_review={confirm.get('needs_review_count')} candidates={len(candidates)}"
    )
    return candidates


def find_candidate(api: ApiClient, title: str) -> dict[str, Any]:
    items = api.get(f"/product/candidates?q={urllib.parse.quote(title)}&page_size=50")["items"]
    for item in items:
        if item.get("title") == title:
            return item
    raise RuntimeError(f"Candidate not found: {title}")


def ensure_product_from_dd(
    api: ApiClient,
    *,
    candidate_title: str,
    name: str,
    category: str,
    brand: str,
    supplier: str,
    points: list[str],
    specs: dict[str, Any],
    dd_inputs: dict[str, str],
    ops_note: str,
    skus: list[dict[str, Any]],
) -> dict[str, Any]:
    candidate = find_candidate(api, candidate_title)
    candidate_id = candidate["id"]
    dds = api.get(f"/product/due-diligences?candidate_id={candidate_id}&page_size=50")["items"]
    in_library = next((d for d in dds if d.get("status") == "in_library" and d.get("saved_to_spu_id")), None)
    if in_library is not None:
        dd_detail = api.get(f"/product/due-diligences/{in_library['id']}")
        ai = dd_detail.get("ai_suggestion") or {}
        if ai.get("conclusion") == "need_more" and dd_detail.get("product_cost") is not None:
            api.post(
                f"/product/due-diligences/{in_library['id']}/actions/generate-ai",
                {"force": True},
                idempotency_key=f"seed-ai-refresh-{in_library['id']}-after-inputs-v1",
                allow_error=True,
            )
            print(f"[dd] refreshed AI suggestion for {in_library['code']} after inputs")
        spu = api.get(f"/product/products/{in_library['saved_to_spu_id']}")
    else:
        active = next((d for d in dds if d.get("status") in {"draft", "pending_confirm"}), None)
        if active is None:
            active = api.post("/product/due-diligences", {"candidate_id": candidate_id})
            print(f"[dd] created {active['code']} for {candidate_title}")
        dd_id = active["id"]
        dd = api.get(f"/product/due-diligences/{dd_id}")
        if dd["status"] == "draft":
            api.patch(
                f"/product/due-diligences/{dd_id}",
                {
                    **dd_inputs,
                    "ops_suggestion": {"conclusion": "shelvable", "note": ops_note},
                    "version": dd["version"],
                },
            )
            dd = api.get(f"/product/due-diligences/{dd_id}")
            ai = dd.get("ai_suggestion") or {}
            if not ai or ai.get("conclusion") == "need_more":
                api.post(
                    f"/product/due-diligences/{dd_id}/actions/generate-ai",
                    {"force": bool(ai)},
                    idempotency_key=f"seed-ai-{dd_id}-after-inputs-v1",
                    allow_error=True,
                )
                dd = api.get(f"/product/due-diligences/{dd_id}")
            dd = api.post(
                f"/product/due-diligences/{dd_id}/actions/save-draft",
                {"ops_suggestion": {"conclusion": "shelvable", "note": ops_note}, "version": dd["version"]},
            )
            dd = api.post(f"/product/due-diligences/{dd_id}/actions/submit", {"version": dd["version"]})
        if dd["status"] == "pending_confirm":
            saved = api.post(
                f"/product/due-diligences/{dd_id}/actions/save-to-library",
                {"skus": skus, "version": dd["version"]},
                idempotency_key=f"seed-save-due-diligence-{dd_id}-v1",
                allow_error=True,
            )
            if saved.get("_status") == 409 or (saved.get("payload") or {}).get("code") == "PRODUCT_SKU_DUPLICATE":
                saved = api.post(
                    f"/product/due-diligences/{dd_id}/actions/save-to-library",
                    {"version": dd["version"]},
                    idempotency_key=f"seed-save-due-diligence-{dd_id}-fallback",
                )
            else:
                saved = saved["payload"]["data"]
            spu = saved["spu"]
            print(f"[dd] {dd['code']} saved to library -> {spu['code']} {spu['id']}")
        else:
            spu = api.get(f"/product/products/{active.get('saved_to_spu_id')}")

    spu_id = spu["id"] if "id" in spu and "spu" not in spu else spu["spu"]["id"]
    product = api.get(f"/product/products/{spu_id}")
    if product["name"] != name:
        api.patch(
            f"/product/products/{spu_id}",
            {
                "name": name,
                "category": category,
                "brand": brand,
                "supplier": supplier,
                "status": "normal",
                "core_selling_points": points,
                "specs": specs,
                "version": product["version"],
            },
        )
        print(f"[product] updated {product['code']} -> {name}")
    return api.get(f"/product/products/{spu_id}")


def ensure_manual_product(api: ApiClient) -> dict[str, Any]:
    name = "Ceramic Non-Stick Frying Pan 28cm"
    existing = api.get(f"/product/products?q={urllib.parse.quote(name)}&page_size=20")["items"]
    found = next((p for p in existing if p.get("name") == name), None)
    if found is not None:
        print(f"[product] exists manual {found['code']} {found['id']}")
        return api.get(f"/product/products/{found['id']}")
    file_obj = api.upload_file(
        content=PNG_1X1,
        filename="manual-pan-cover.png",
        purpose="product_upload",
        idempotency_key="seed-upload-manual-pan-cover-v1",
    )
    uploaded = api.post(
        "/product/products/manual-uploads",
        {
            "name": name,
            "category": "Home & Kitchen",
            "brand": "AuroraLiving",
            "supplier": "Aurora Own Factory",
            "sku_code": "SKU-PAN-028",
            "cost_price": "11.50",
            "suggested_price": "39.99",
            "core_selling_points": [
                "ceramic non-stick coating",
                "even heat distribution",
                "dishwasher safe",
                "ergonomic handle",
            ],
            "reason": "自主研发秋季新品，免除选品尽调，直接进入商品库",
            "files": [{"file_id": file_obj["id"], "role": "cover"}],
            "specs": {"diameter_cm": 28, "material": "Aluminum + Ceramic coating", "weight_g": 870},
        },
    )
    spu_id = uploaded["spu"]["id"]
    print(f"[product] manual upload {uploaded['spu']['code']} {spu_id}")
    return api.get(f"/product/products/{spu_id}")


def ensure_seo(api: ApiClient, store_id: str, store_code: str) -> None:
    api.put(f"/product/sites/{store_id}/seo", SEO_BY_CODE[store_code])
    print(f"[seo] ensured {store_code}")


def seed_assets_for_product(api: ApiClient, product: dict[str, Any]) -> dict[str, dict[str, Any]]:
    spu_id = product["id"]
    spu_code = product["code"]
    assets = api.get(f"/product/assets?spu_id={spu_id}&page_size=100")["items"]
    by_key = {
        (a.get("usage_scope") or {}).get("seed_key"): a
        for a in assets
        if (a.get("usage_scope") or {}).get("seed_key")
    }
    result: dict[str, dict[str, Any]] = {}
    for role, seed_key in (("main", f"seed:{spu_code}:main"), ("detail", f"seed:{spu_code}:detail")):
        if seed_key in by_key:
            result[role] = by_key[seed_key]
            continue
        file_obj = api.upload_file(
            content=PNG_1X1,
            filename=f"{spu_code.lower()}-{role}.png",
            purpose="product_upload",
            idempotency_key=f"seed-upload-{spu_code}-{role}-v1",
        )
        asset = api.post(
            "/product/assets",
            {
                "file_id": file_obj["id"],
                "asset_type": "image",
                "role": role,
                "spu_id": spu_id,
                "mime_type": "image/png",
                "size_bytes": len(PNG_1X1),
                "width": 1024,
                "height": 1024,
                "compliance_status": "passed",
                "usage_scope": {
                    "seed_key": seed_key,
                    "spu_code": spu_code,
                    "role": role,
                    "note": "演示素材：共享站点可用",
                },
            },
        )
        result[role] = asset
        print(f"[asset] {spu_code} {role} -> {asset['code']} {asset['id']}")
    return result


def ensure_media_generation(
    api: ApiClient,
    product: dict[str, Any],
    main_asset: dict[str, Any],
    *,
    store_id: str | None,
) -> str | None:
    spu_id = product["id"]
    spu_code = product["code"]
    idem_key = f"seed-media-task-{spu_code}-v1"
    payload = {
        "spu_id": spu_id,
        "store_id": store_id,
        "core_selling_points": product.get("core_selling_points") or [],
        "product_details": f"{product['name']} 材质与尺寸参数详见详情页；保持商品外观一致，突出真实使用场景。",
        "reference_images": [{"asset_id": main_asset["id"], "role": "main", "is_primary": True}],
        "reference_usage": "subject_fidelity",
        "reference_strength": "0.65",
        "style_preset": "real_scene",
        "style_extra": "warm natural light, clean modern kitchen counter",
        "avoid_elements": ["文字乱码", "商品变形", "水印"],
        "background_type": "scene",
        "background_color": None,
        "background_scene": "明亮现代厨房台面，浅木纹，绿植点缀，柔和自然光",
        "composition": "center_whitespace",
        "asset_type": "image",
        "aspect_ratio": "1:1",
        "resolution": 1024,
        "count": 2,
        "workflow_template": "product_scene_v2",
        "workflow_version": "1.0.0",
        "draft_id": None,
    }
    task = api.post("/product/media-gen/tasks", payload, idempotency_key=idem_key)
    task_id = task["task_id"]
    task = poll(
        lambda: api.get(f"/product/media-gen/tasks/{task_id}"),
        lambda t: t.get("status") in {"succeeded", "partially_succeeded", "failed", "cancelled"},
        timeout=90,
        label=f"media task {task_id}",
    )
    if task["status"] in {"failed", "cancelled"}:
        api.request("DELETE", f"/product/media-gen/tasks/{task_id}", allow_error=True)
        task = api.post("/product/media-gen/tasks", payload, idempotency_key=idem_key)
        task_id = task["task_id"]
        task = poll(
            lambda: api.get(f"/product/media-gen/tasks/{task_id}"),
            lambda t: t.get("status") in {"succeeded", "partially_succeeded", "failed", "cancelled"},
            timeout=90,
            label=f"media task retry {task_id}",
        )
        if task["status"] in {"failed", "cancelled"}:
            raise RuntimeError(f"Media task {task_id} {task['status']}: {task.get('error_message')}")
    candidates = task.get("candidates") or []
    chosen = next((c for c in candidates if c.get("status") == "selected"), None)
    if chosen is None:
        chosen = next((c for c in candidates if c.get("status") == "generated"), None)
    if chosen is None:
        raise RuntimeError(f"Media task {task_id} has no selectable candidate")
    selected = api.post(
        f"/product/media-gen/candidates/{chosen['id']}/actions/select",
        {"spu_id": spu_id, "role": "scene", "store_id": store_id},
    )
    asset = selected["asset"]
    print(f"[media] {spu_code} task {task['code'] if 'code' in task else task_id} selected asset {asset['code']}")
    return asset["id"]


def ensure_content(
    api: ApiClient,
    product: dict[str, Any],
    *,
    store_id: str,
    publish: bool,
) -> dict[str, Any]:
    spu_id = product["id"]
    spu_code = product["code"]
    contents = api.get(f"/product/products/{spu_id}/contents?store_id={store_id}&page_size=50")["items"]
    if publish:
        existing = next((c for c in contents if c.get("status") == "published"), None)
        if existing is not None:
            print(f"[content] {spu_code} store={store_id} already published rev{existing['revision']}")
            return existing
    active = next(
        (c for c in contents if c.get("status") in {"generated", "compliance_failed"}),
        None,
    )
    if active is None:
        active = api.post(
            f"/product/products/{spu_id}/contents",
            {
                "store_id": store_id,
                "instructions": f"突出 {product['name']} 的核心卖点与使用场景，保持现有视觉风格。",
            },
        )
        print(
            f"[content] {spu_code} store={store_id} generated rev{active['revision']} status={active['status']}"
        )
    checked = api.post(f"/product/contents/{active['id']}/actions/check")
    draft = checked["content"]
    if draft["status"] != "generated":
        raise RuntimeError(f"Content checks failed for {spu_code} store={store_id}: {draft.get('checks')}")
    if not publish:
        print(f"[content] {spu_code} store={store_id} kept draft rev{draft['revision']}")
        return draft
    published = api.post(
        f"/product/contents/{draft['id']}/actions/publish",
        {
            "confirmed": True,
            "version": draft["version"],
            "note": "运营人工确认发布（演示数据）",
        },
        idempotency_key=f"seed-publish-content-{draft['id']}-rev{draft['revision']}",
    )
    print(f"[content] {spu_code} store={store_id} published rev{published['revision']}")
    return published


def get_listing_group(api: ApiClient, spu_id: str) -> dict[str, dict[str, Any]]:
    groups = api.get(f"/product/listings?spu_ids={spu_id}&page_size=50")["items"]
    if not groups:
        return {}
    group = next((g for g in groups if g["spu"]["id"] == spu_id), None)
    if group is None:
        return {}
    return {item["store_id"]: item for item in group.get("listings") or []}


def wait_listing_status(
    api: ApiClient,
    listing_id: str,
    allowed: set[str],
    *,
    timeout: float = 90,
) -> dict[str, Any]:
    return poll(
        lambda: api.get(f"/product/listings/{listing_id}"),
        lambda item: item.get("status") in allowed,
        timeout=timeout,
        label=f"listing {listing_id}",
    )


def publish_and_settle(
    api: ApiClient,
    product: dict[str, Any],
    *,
    items: list[dict[str, Any]],
    idempotency_key: str,
    approvals: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    approvals = approvals or {}
    results = api.post(
        "/product/listings/publish",
        {"spu_id": product["id"], "items": items, "mode": "publish"},
        idempotency_key=idempotency_key,
    )["results"]
    final: list[dict[str, Any]] = []
    for result in results:
        store_id = result["store_id"]
        status = result.get("status")
        listing_id = result["listing_id"]
        print(f"[listing] {product['code']} store={store_id} initial={status}")
        if status == "awaiting_approval" and result.get("approval_id"):
            decision = approvals.get(store_id, "approve")
            action = "approve" if decision == "approve" else "reject"
            api.post(
                f"/platform/approvals/{result['approval_id']}/actions/{action}",
                {"note": "演示审批：通过" if action == "approve" else "演示审批：德国站合规材料待补充，退回修改"},
                allow_error=True,
            )
            if action == "approve":
                detail = wait_listing_status(api, listing_id, {"published", "failed"})
            else:
                detail = api.get(f"/product/listings/{listing_id}")
        elif status in {"queued", "running", "publishing"}:
            detail = wait_listing_status(api, listing_id, {"published", "failed", "unpublished"})
        else:
            detail = api.get(f"/product/listings/{listing_id}")
        print(f"[listing] {product['code']} store={store_id} final={detail.get('status')}")
        final.append(detail)
    return final


def ensure_listings(api: ApiClient, products: dict[str, dict[str, Any]], stores: dict[str, dict[str, Any]]) -> None:
    us = stores["US01"]["id"]
    uk = stores["UK01"]["id"]
    de = stores["DE01"]["id"]

    organizer = products["organizer"]
    existing = get_listing_group(api, organizer["id"])
    if all(store_id in existing for store_id in (us, uk, de)):
        print("[listing] organizer already has all store listings")
    else:
        publish_and_settle(
            api,
            organizer,
            items=[{"store_id": us}, {"store_id": uk}, {"store_id": de}],
            idempotency_key=f"seed-listing-{organizer['code']}-batch-v1",
            approvals={us: "approve", uk: "approve", de: "reject"},
        )

    tray = products["tray"]
    existing = get_listing_group(api, tray["id"])
    for code, store_id, key_suffix in (
        ("US01", us, "us"),
        ("UK01", uk, "uk"),
    ):
        if store_id in existing:
            print(f"[listing] tray {code} exists status={existing[store_id].get('status')}")
            continue
        publish_and_settle(
            api,
            tray,
            items=[{"store_id": store_id}],
            idempotency_key=f"seed-listing-{tray['code']}-{key_suffix}-v1",
        )

    existing = get_listing_group(api, tray["id"])
    de_item = existing.get(de)
    if de_item is None:
        publish_and_settle(
            api,
            tray,
            items=[{"store_id": de}],
            idempotency_key=f"seed-listing-{tray['code']}-de-v1",
        )
        existing = get_listing_group(api, tray["id"])
        de_item = existing.get(de)
    if de_item is not None and de_item.get("status") == "published":
        api.post(
            f"/product/listings/{de_item['id']}/actions/unpublish",
            {"confirm": True, "reason": "德国站限时下架，等待本地化详情页复核"},
            idempotency_key=f"seed-unpublish-{tray['code']}-de-v1",
        )
        unpublished = wait_listing_status(api, de_item["id"], {"unpublished", "failed"})
        print(f"[listing] tray DE01 unpublished -> {unpublished.get('status')}")
    elif de_item is not None:
        print(f"[listing] tray DE01 exists status={de_item.get('status')}")

    pan = products["pan"]
    existing = get_listing_group(api, pan["id"])
    if us in existing:
        print(f"[listing] pan US01 exists status={existing[us].get('status')}")
    else:
        publish_and_settle(
            api,
            pan,
            items=[{"store_id": us}],
            idempotency_key=f"seed-listing-{pan['code']}-us-v1",
        )


def mark_duplicate(api: ApiClient, title: str) -> None:
    candidate = find_candidate(api, title)
    if candidate.get("status") == "duplicate":
        print(f"[candidate] {title} already duplicate")
        return
    api.post(
        f"/product/candidates/{candidate['id']}/actions/mark-duplicate",
        {"note": "与 Portable Blender Demo 1 同款同供应商，标记重复"},
    )
    print(f"[candidate] {title} marked duplicate")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Shopify Manager product domain demo data via API")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080/api/v1")
    args = parser.parse_args()
    api = ApiClient(args.base_url)

    stores = ensure_stores(api)
    ensure_crawl_templates(api, stores)

    meta_candidates = run_crawl_task(
        api,
        key="seed-crawl-meta-kitchen-organizer-v1",
        source_type="meta_ad_library",
        query={"keyword": "kitchen organizer", "category": "Home & Kitchen", "country": "US"},
        max_items=8,
        target_store_id=stores["US01"]["id"],
    )
    blender_candidates = run_crawl_task(
        api,
        key="seed-crawl-sellersprite-portable-blender-v1",
        source_type="sellersprite",
        query={"keyword": "portable blender", "category": "Kitchen", "marketplace": "US"},
        max_items=6,
        target_store_id=stores["UK01"]["id"],
    )
    print(f"[crawl] candidates meta={len(meta_candidates)} sellersprite={len(blender_candidates)}")
    mark_duplicate(api, "Portable Blender Demo 2")

    for code in ("US01", "UK01", "DE01"):
        ensure_seo(api, stores[code]["id"], code)

    organizer = ensure_product_from_dd(
        api,
        candidate_title="Kitchen Organizer Demo 1",
        name="Bamboo Kitchen Drawer Organizer",
        category="Home & Kitchen",
        brand="AuroraLiving",
        supplier="Zhejiang Bamboo Crafts",
        points=[
            "natural bamboo frame",
            "4 adjustable compartments",
            "fits standard 45cm drawers",
            "easy wipe-clean surface",
        ],
        specs={"material": "Bamboo + food-grade PP", "size_cm": "43 x 30 x 5", "weight_g": 860},
        dd_inputs={
            "product_cost": "8.20",
            "logistics_cost": "2.40",
            "sale_price": "27.99",
            "target_roas": "3.2",
            "platform_fee_pct": "0.03",
            "refund_rate_pct": "0.02",
        },
        ops_note="家居收纳热销款，净利与退货率可控，符合站点合规要求",
        skus=[
            {
                "code": "SKU-ORG-BAMBOO-A",
                "name": "Bamboo Kitchen Drawer Organizer - 4 Compartments",
                "attributes": {"compartments": "4", "color": "natural"},
                "cost_baseline": "8.20",
                "suggested_price": "27.99",
            },
            {
                "code": "SKU-ORG-BAMBOO-B",
                "name": "Bamboo Kitchen Drawer Organizer - 5 Compartments",
                "attributes": {"compartments": "5", "color": "natural"},
                "cost_baseline": "9.10",
                "suggested_price": "29.99",
            },
        ],
    )

    tray = ensure_product_from_dd(
        api,
        candidate_title="Kitchen Organizer Demo 2",
        name="Expandable Cutlery Drawer Tray",
        category="Home & Kitchen",
        brand="AuroraLiving",
        supplier="Ningbo Homeware Co.",
        points=[
            "expandable 30-48cm width",
            "6 cutlery sections",
            "non-slip silicone grips",
            "stackable design",
        ],
        specs={"material": "ABS + silicone", "width_cm": "30-48", "weight_g": 640},
        dd_inputs={
            "product_cost": "6.10",
            "logistics_cost": "1.90",
            "sale_price": "22.49",
            "target_roas": "3.0",
            "platform_fee_pct": "0.03",
            "refund_rate_pct": "0.025",
        },
        ops_note="小件轻物流，扩展开合卖点清晰，具备复购潜力",
        skus=[
            {
                "code": "SKU-TRAY-EXP-A",
                "name": "Expandable Cutlery Drawer Tray - Grey",
                "attributes": {"color": "grey", "sections": "6"},
                "cost_baseline": "6.10",
                "suggested_price": "22.49",
            },
            {
                "code": "SKU-TRAY-EXP-B",
                "name": "Expandable Cutlery Drawer Tray - White",
                "attributes": {"color": "white", "sections": "6"},
                "cost_baseline": "6.10",
                "suggested_price": "22.49",
            },
        ],
    )

    pan = ensure_manual_product(api)
    products = {"organizer": organizer, "tray": tray, "pan": pan}

    media_assets: dict[str, str] = {}
    for key in ("organizer", "tray", "pan"):
        product = products[key]
        assets = seed_assets_for_product(api, product)
        if key in {"organizer", "tray"}:
            media_asset_id = ensure_media_generation(
                api,
                product,
                assets["main"],
                store_id=stores["US01"]["id"],
            )
            if media_asset_id:
                media_assets[key] = media_asset_id

    for key in ("organizer", "tray"):
        product = products[key]
        for code in ("US01", "UK01", "DE01"):
            ensure_content(api, product, store_id=stores[code]["id"], publish=True)

    ensure_content(api, pan, store_id=stores["US01"]["id"], publish=True)
    ensure_content(api, pan, store_id=stores["UK01"]["id"], publish=True)
    ensure_content(api, pan, store_id=stores["DE01"]["id"], publish=False)

    ensure_listings(api, products, stores)

    summary = {
        "stores": api.get("/shared/stores?page_size=100")["total"],
        "crawl_templates": api.get("/product/crawl-templates?page_size=100")["total"],
        "crawl_tasks": api.get("/product/crawl-tasks?page_size=100")["total"],
        "candidates": api.get("/product/candidates?page_size=100")["total"],
        "due_diligences": api.get("/product/due-diligences?page_size=100")["total"],
        "products": api.get("/product/products?page_size=100")["total"],
        "assets": api.get("/product/assets?page_size=100")["total"],
        "media_tasks": api.get("/product/media-gen/tasks?page_size=100")["total"],
        "listings": api.get("/product/listings?page_size=100")["total"],
    }
    print("\n=== Seed completed ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps({k: {"id": v["id"], "code": v["code"]} for k, v in products.items()}, ensure_ascii=False, indent=2))
    print(json.dumps({k: {"id": v["id"], "code": v["code"]} for k, v in stores.items()}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

