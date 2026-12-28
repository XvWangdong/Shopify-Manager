from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Integer, Numeric, String, Text

from app.models.base import Base, JSONType, created_at_col, id_col, updated_at_col


class Spu(Base):
    __tablename__ = "spu"

    id = id_col()
    code = Column(String(32), nullable=False, unique=True)
    name = Column(String(512), nullable=False)
    category = Column(String(128), nullable=False, default="")
    brand = Column(String(128), nullable=True)
    supplier = Column(String(128), nullable=True)
    source_type = Column(String(24), nullable=False)
    source_dd_id = Column(String(36), nullable=True, index=True)
    source_candidate_id = Column(String(36), nullable=True)
    status = Column(String(16), nullable=False, default="normal")
    cost_price = Column(Numeric(18, 4), nullable=False, default=0)
    suggested_price = Column(Numeric(18, 4), nullable=False, default=0)
    currency = Column(String(3), nullable=False, default="USD")
    core_selling_points = Column(JSONType, nullable=False, default=list)
    specs = Column(JSONType, nullable=False, default=dict)
    images = Column(JSONType, nullable=False, default=list)
    created_by = Column(String(36), nullable=False)
    updated_by = Column(String(36), nullable=True)
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)


class Sku(Base):
    __tablename__ = "sku"

    id = id_col()
    spu_id = Column(String(36), ForeignKey("spu.id"), nullable=False, index=True)
    code = Column(String(64), nullable=False, unique=True)
    name = Column(String(256), nullable=True)
    attributes = Column(JSONType, nullable=False, default=dict)
    cost_baseline = Column(Numeric(18, 4), nullable=False, default=0)
    suggested_price = Column(Numeric(18, 4), nullable=True)
    status = Column(String(16), nullable=False, default="active")
    created_by = Column(String(36), nullable=False)
    updated_by = Column(String(36), nullable=True)
    created_at = created_at_col()
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)


class CatalogProvenance(Base):
    __tablename__ = "catalog_provenance"

    id = id_col()
    spu_id = Column(String(36), ForeignKey("spu.id"), nullable=False, index=True)
    source_type = Column(String(24), nullable=False)
    source_dd_id = Column(String(36), nullable=True)
    uploaded_by = Column(String(36), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), nullable=False)
    reason = Column(Text, nullable=False)
    files = Column(JSONType, nullable=False, default=list)
    snapshot = Column(JSONType, nullable=False, default=dict)
    created_at = created_at_col()


class SiteSeo(Base):
    __tablename__ = "site_seo"

    id = id_col()
    store_id = Column(String(36), nullable=False, unique=True)
    store_code = Column(String(16), nullable=False)
    locale = Column(String(16), nullable=False, default="en-US")
    site_name = Column(String(128), nullable=False, default="")
    primary_color = Column(String(16), nullable=True)
    default_aspect_ratio = Column(String(8), nullable=False, default="1:1")
    title_template = Column(String(256), nullable=True)
    description_template = Column(String(512), nullable=True)
    keywords = Column(JSONType, nullable=False, default=list)
    compliance_words = Column(JSONType, nullable=False, default=list)
    timezone = Column(String(64), nullable=False, default="UTC")
    status = Column(String(16), nullable=False, default="active")
    created_at = created_at_col()
    updated_by = Column(String(36), nullable=True)
    updated_at = updated_at_col()
    version = Column(Integer, nullable=False, default=1)
