from __future__ import annotations

import os
import re
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool, text
from sqlalchemy.engine import make_url

from app.config import settings
from app.database import Base
import app.models  # noqa: F401  (registers all ORM tables on Base.metadata)

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

_SCHEMA_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _database_url() -> str:
    configured = (config.get_main_option("sqlalchemy.url") or "").strip()
    if configured:
        return configured
    env_url = os.getenv("DATABASE_URL")
    if env_url:
        return env_url
    return settings.database_url


def _is_postgres_url(url: str) -> bool:
    try:
        backend = make_url(url).get_backend_name()
    except Exception:
        return url.startswith(("postgresql", "postgres"))
    return backend.startswith("postgres")


def _schema(url: str) -> str | None:
    if not settings.db_schema:
        return None
    if not _is_postgres_url(url):
        return None
    return settings.db_schema


def run_migrations_offline() -> None:
    url = _database_url()
    schema = _schema(url)
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        version_table_schema=schema,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = _database_url()
    schema = _schema(url)
    connectable = create_engine(url, poolclass=pool.NullPool, future=True)

    with connectable.connect() as connection:
        if schema:
            if not _SCHEMA_RE.match(schema):
                raise ValueError(f"Invalid database schema name: {schema!r}")
            connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))
            connection.commit()

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            version_table_schema=schema,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
