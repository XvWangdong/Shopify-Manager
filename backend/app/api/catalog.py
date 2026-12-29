from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.auth import ActorContext, require_perm
from app.database import get_db
from app.envelope import ok
from app.schemas import (
    ManualUploadRequest,
    ProductAssetLink,
    ProductPatch,
    SiteSeoUpsert,
    SkuCreate,
)
from app.services import catalog as catalog_service

router = APIRouter(prefix="/api/v1/product", tags=["product-catalog"])


@router.get("/products")
def get_products(
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    q: str | None = None,
    source_type: str | None = None,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
):
    return ok(
        request,
        catalog_service.list_products(
            db,
            actor,
            q=q,
            source_type=source_type,
            status=status,
            page=page,
            page_size=page_size,
        ),
    )


@router.post("/products/manual-uploads", status_code=201)
def post_manual_upload(
    request: Request,
    payload: ManualUploadRequest,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:catalog")),
):
    return ok(request, catalog_service.manual_upload(db, actor, payload))


@router.get("/products/{product_id}")
def get_product(
    product_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    return ok(request, catalog_service.get_product(db, actor, product_id))


@router.patch("/products/{product_id}")
def patch_product(
    product_id: str,
    request: Request,
    payload: ProductPatch,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:catalog")),
):
    return ok(request, catalog_service.patch_product(db, actor, product_id, payload))


@router.get("/products/{product_id}/provenance")
def get_product_provenance(
    product_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    rows = catalog_service.provenance(db, actor, product_id)
    return ok(request, {"items": rows, "provenance": rows})


@router.get("/products/{product_id}/assets")
def get_product_assets(
    product_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
    role: str | None = None,
):
    rows = catalog_service.list_product_assets(db, actor, product_id, role=role)
    return ok(request, {"items": rows, "assets": rows})


@router.post("/products/{product_id}/assets")
def post_product_assets(
    product_id: str,
    request: Request,
    payload: ProductAssetLink,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:catalog")),
):
    rows = catalog_service.link_product_assets(db, actor, product_id, payload)
    return ok(request, {"items": rows, "assets": rows})


@router.get("/products/{product_id}/skus")
def get_product_skus(
    product_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    rows = catalog_service.list_skus(db, actor, product_id)
    return ok(request, {"items": rows, "skus": rows})


@router.post("/products/{product_id}/skus", status_code=201)
def post_product_skus(
    product_id: str,
    request: Request,
    payload: SkuCreate,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:catalog")),
):
    return ok(request, catalog_service.add_sku(db, actor, product_id, payload))


@router.get("/sites/{store_id}/seo")
def get_site_seo(
    store_id: str,
    request: Request,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:read")),
):
    return ok(request, catalog_service.get_site_seo(db, actor, store_id))


@router.put("/sites/{store_id}/seo")
def put_site_seo(
    store_id: str,
    request: Request,
    payload: SiteSeoUpsert,
    db: Session = Depends(get_db),
    actor: ActorContext = Depends(require_perm("product:write")),
):
    return ok(request, catalog_service.upsert_site_seo(db, actor, store_id, payload))
