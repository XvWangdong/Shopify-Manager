from __future__ import annotations

import logging
import re
import threading
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver

from app.config import settings

logger = logging.getLogger(__name__)

_cache_lock = threading.RLock()
_cached_saver: Any | None = None
_cached_cm: Any | None = None

_POSTGRES_URL_PREFIXES = ("postgresql", "postgres")
_SQLALCHEMY_PG_DRIVER_RE = re.compile(r"^(postgres(?:ql)?)\+[A-Za-z0-9_]+://")


def _is_postgres_url(url: str) -> bool:
    return url.startswith(_POSTGRES_URL_PREFIXES)


def _normalize_psycopg_url(url: str) -> str:
    """Convert SQLAlchemy driver URLs such as postgresql+psycopg:// to libpq URLs."""
    return _SQLALCHEMY_PG_DRIVER_RE.sub(r"\1://", url)


def build_checkpointer():
    """Return a LangGraph checkpointer for the configured database.

    PostgreSQL usage is opt-in via LANGGRAPH_POSTGRES_CHECKPOINTER=true and a
    postgres database URL. The default (SQLite/tests) always returns a fresh
    InMemorySaver. Postgres failures log a warning and fall back to memory.
    """
    global _cached_saver, _cached_cm

    if not settings.postgres_checkpointer:
        return InMemorySaver()
    if not _is_postgres_url(settings.database_url):
        return InMemorySaver()

    with _cache_lock:
        if _cached_saver is not None:
            return _cached_saver

        cm = None
        try:
            from langgraph.checkpoint.postgres import PostgresSaver

            psycopg_url = _normalize_psycopg_url(settings.database_url)
            cm = PostgresSaver.from_conn_string(psycopg_url)
            saver = cm.__enter__()

            schema = (settings.postgres_checkpointer_schema or "").strip()
            if schema:
                from psycopg import sql as psycopg_sql

                with saver.conn.cursor() as cur:
                    cur.execute(
                        psycopg_sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(
                            psycopg_sql.Identifier(schema)
                        )
                    )
                    cur.execute(
                        psycopg_sql.SQL("SET search_path TO {}, public").format(
                            psycopg_sql.Identifier(schema)
                        )
                    )

            saver.setup()
            _cached_saver = saver
            _cached_cm = cm
            return saver
        except Exception as exc:  # pragma: no cover - requires a failing postgres deployment
            logger.warning("Postgres checkpointer unavailable (%s); falling back to InMemorySaver", exc)
            if cm is not None:
                try:
                    cm.__exit__(type(exc), exc, exc.__traceback__)
                except Exception:
                    pass
            return InMemorySaver()


def reset_checkpointer_cache() -> None:
    """Clear the cached Postgres checkpointer and close its connection."""
    global _cached_saver, _cached_cm

    with _cache_lock:
        cm = _cached_cm
        _cached_saver = None
        _cached_cm = None
        if cm is not None:
            try:
                cm.__exit__(None, None, None)
            except Exception:
                logger.warning("Failed to close cached Postgres checkpointer connection", exc_info=True)
