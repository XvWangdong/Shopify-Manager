from __future__ import annotations

import re
from collections.abc import Generator
from datetime import datetime, timezone

from sqlalchemy import JSON, MetaData, create_engine, event, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

JSONType = JSON().with_variant(JSONB(), "postgresql")
_SCHEMA_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    metadata = MetaData(schema=settings.db_schema)


_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=_connect_args, future=True, pool_pre_ping=True)

if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def _sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _ensure_schema(schema: str | None) -> None:
    if engine.dialect.name != "postgresql" or not schema:
        return
    if not _SCHEMA_RE.match(schema):
        raise ValueError(f"Invalid schema name: {schema!r}")
    with engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))


def init_db() -> None:
    import app.models  # noqa: F401
    import app.shared.models  # noqa: F401
    from app.shared.models import SharedBase
    from app.shared.seed import seed_shared_defaults

    _ensure_schema(Base.metadata.schema)
    _ensure_schema(SharedBase.metadata.schema)
    Base.metadata.create_all(bind=engine)
    SharedBase.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        seed_shared_defaults(conn)


def reset_db() -> None:
    import app.models  # noqa: F401
    import app.shared.models  # noqa: F401
    from app.shared.models import SharedBase
    from app.shared.seed import seed_shared_defaults

    SharedBase.metadata.drop_all(bind=engine)
    Base.metadata.drop_all(bind=engine)
    _ensure_schema(Base.metadata.schema)
    _ensure_schema(SharedBase.metadata.schema)
    Base.metadata.create_all(bind=engine)
    SharedBase.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        seed_shared_defaults(conn)
