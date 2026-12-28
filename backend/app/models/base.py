from __future__ import annotations

import uuid

from sqlalchemy import Column, DateTime, Integer, String

from app.database import Base, JSONType, utcnow


def new_id() -> str:
    return str(uuid.uuid4())


def id_col():
    return Column(String(36), primary_key=True, default=new_id)


def created_at_col():
    return Column(DateTime(timezone=True), nullable=False, default=utcnow)


def updated_at_col():
    return Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


__all__ = ["Base", "JSONType", "new_id", "id_col", "created_at_col", "updated_at_col", "Integer"]
