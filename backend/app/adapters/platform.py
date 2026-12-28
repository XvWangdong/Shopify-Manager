from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class PlatformStub:
    """Local in-memory PlatformGateway stub for development/tests."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._approvals: dict[str, dict[str, Any]] = {}
        self._approval_idem: dict[str, str] = {}
        self._files: dict[str, str] = {}
        self._shopify_keys: dict[str, dict[str, Any]] = {}
        self._seq = 1000

    def reset(self) -> None:
        with self._lock:
            self._approvals.clear()
            self._approval_idem.clear()
            self._files.clear()
            self._shopify_keys.clear()
            self._seq = 1000

    # --- approvals ---
    def create_approval(
        self,
        *,
        object_type: str,
        object_id: str,
        idempotency_key: str,
        title: str,
        risk_level: str = "R2",
        impact: str = "",
        reason: str = "",
        correlation: dict[str, Any] | None = None,
        requested_by: str | None = None,
    ) -> dict[str, Any]:
        with self._lock:
            existing_id = self._approval_idem.get(idempotency_key)
            if existing_id:
                return dict(self._approvals[existing_id])
            approval_id = str(uuid.uuid4())
            approval = {
                "id": approval_id,
                "object_type": object_type,
                "object_id": object_id,
                "idempotency_key": idempotency_key,
                "title": title,
                "risk_level": risk_level,
                "impact": impact,
                "reason": reason,
                "correlation": correlation or {},
                "requested_by": requested_by,
                "status": "pending",
                "decision_note": None,
                "decided_by": None,
                "decided_at": None,
                "created_at": _now_iso(),
            }
            self._approvals[approval_id] = approval
            self._approval_idem[idempotency_key] = approval_id
            return dict(approval)

    def get_approval(self, approval_id: str) -> dict[str, Any] | None:
        with self._lock:
            approval = self._approvals.get(approval_id)
            return dict(approval) if approval else None

    def decide_approval(
        self,
        approval_id: str,
        decision: str,
        decided_by: str = "dev-approver",
        note: str | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            approval = self._approvals.get(approval_id)
            if not approval:
                return None
            if approval["status"] != "pending":
                return dict(approval)
            approval["status"] = "approved" if decision == "approve" else "rejected"
            approval["decided_by"] = decided_by
            approval["decision_note"] = note
            approval["decided_at"] = _now_iso()
            return dict(approval)

    def cancel_approval(self, approval_id: str) -> dict[str, Any] | None:
        with self._lock:
            approval = self._approvals.get(approval_id)
            if not approval:
                return None
            if approval["status"] == "pending":
                approval["status"] = "cancelled"
            return dict(approval)

    # --- files ---
    def register_generated(
        self,
        object_ref: str,
        mime_type: str = "image/png",
        size_bytes: int = 0,
        sha256: str | None = None,
        idempotency_key: str | None = None,
    ) -> str:
        key = idempotency_key or f"file:{object_ref}"
        with self._lock:
            existing = self._files.get(key)
            if existing:
                return existing
            file_id = str(uuid.uuid4())
            self._files[key] = file_id
            return file_id

    # --- stores / connections ---
    def get_store(self, store_id: str) -> dict[str, Any]:
        raw = store_id or ""
        if raw.startswith("store-"):
            code = raw[len("store-") :].upper()
        elif "-" in raw:
            tail = raw.rsplit("-", 1)[-1]
            code = tail.upper() if len(tail) <= 8 else "S" + tail[-2:].upper()
        else:
            code = raw[-2:].upper() if raw else "UNKNOWN"
        return {"store_id": store_id, "store_code": code}

    def get_store_connection(self, store_id: str) -> dict[str, Any]:
        connected = "offline" not in (store_id or "").lower()
        return {
            "store_id": store_id,
            "platform": "shopify",
            "connected": connected,
            "status": "connected" if connected else "error",
        }

    # --- shopify listing ---
    def upsert_shopify_product(
        self,
        store_id: str,
        payload: dict[str, Any],
        idempotency_key: str,
    ) -> dict[str, Any]:
        with self._lock:
            if idempotency_key in self._shopify_keys:
                return dict(self._shopify_keys[idempotency_key])
            self._seq += 1
            result = {
                "platform_product_id": f"gid://shopify/Product/{self._seq}",
                "platform_handle": f"product-{self._seq}",
                "platform_admin_url": f"https://admin.shopify.com/store/{store_id}/products/{self._seq}",
                "store_id": store_id,
            }
            self._shopify_keys[idempotency_key] = result
            return dict(result)

    def unpublish_shopify_product(
        self,
        store_id: str,
        platform_product_id: str | None = None,
    ) -> dict[str, Any]:
        return {
            "store_id": store_id,
            "platform_product_id": platform_product_id,
            "status": "unpublished",
        }


platform_stub = PlatformStub()

__all__ = ["PlatformStub", "platform_stub"]
