from __future__ import annotations

import importlib.util
from pathlib import Path

from alembic import command
from alembic.config import Config
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import create_engine, inspect

from app.agent import checkpoint as checkpoint_module
from app.agent.checkpoint import build_checkpointer, reset_checkpointer_cache
from app.database import Base

BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_DIR = BACKEND_DIR / "alembic"
VERSIONS_DIR = ALEMBIC_DIR / "versions"


def _load_migration(name: str):
    path = VERSIONS_DIR / name
    spec = importlib.util.spec_from_file_location(f"_migration_{name.replace('.', '_')}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_alembic_ini_and_migrations_exist():
    assert (BACKEND_DIR / "alembic.ini").is_file()
    assert (ALEMBIC_DIR / "env.py").is_file()
    assert (ALEMBIC_DIR / "script.py.mako").is_file()
    assert (ALEMBIC_DIR / "README.md").is_file()

    baseline = _load_migration("0001_initial_product.py")
    rls = _load_migration("0002_product_rls.py")
    assert callable(baseline.upgrade) and callable(baseline.downgrade)
    assert callable(rls.upgrade) and callable(rls.downgrade)
    assert baseline.revision == "0001_initial_product"
    assert baseline.down_revision is None
    assert rls.revision == "0002_product_rls"
    assert rls.down_revision == baseline.revision

    baseline_src = (VERSIONS_DIR / "0001_initial_product.py").read_text(encoding="utf-8")
    assert "import app.models" in baseline_src
    assert "Base.metadata.create_all" in baseline_src
    assert "Base.metadata.drop_all" in baseline_src

    table_names = set(Base.metadata.tables.keys())
    assert {"crawl_task", "candidate", "listing", "site_seo", "content_draft"} <= table_names


def test_alembic_upgrade_sqlite(tmp_path, monkeypatch):
    db_path = tmp_path / "alembic-test.db"
    url = f"sqlite:///{db_path.as_posix()}"

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(ALEMBIC_DIR))
    cfg.set_main_option("sqlalchemy.url", url)
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("PRODUCT_DB_SCHEMA", raising=False)

    command.upgrade(cfg, "head")

    engine = create_engine(url, future=True)
    try:
        tables = set(inspect(engine).get_table_names())
        assert {"crawl_task", "candidate", "listing", "alembic_version"} <= tables
        with engine.connect() as conn:
            version = conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
        assert version == "0002_product_rls"
    finally:
        engine.dispose()

    command.downgrade(cfg, "base")

    engine = create_engine(url, future=True)
    try:
        tables = set(inspect(engine).get_table_names())
        assert "crawl_task" not in tables
        assert "candidate" not in tables
        assert "listing" not in tables
    finally:
        engine.dispose()


def test_rls_sql_contains_policies():
    source = (VERSIONS_DIR / "0002_product_rls.py").read_text(encoding="utf-8")
    assert "ENABLE ROW LEVEL SECURITY" in source
    assert "DISABLE ROW LEVEL SECURITY" in source
    assert "current_setting('app.site_scope'" in source
    assert "DROP POLICY IF EXISTS" in source
    assert "store_id IS NULL" in source
    for table in (
        "site_seo",
        "content_draft",
        "listing",
        "timeline_events",
        "media_gen_task",
        "media_gen_draft",
        "asset",
    ):
        assert table in source
    assert "postgresql" in source

    rls = _load_migration("0002_product_rls.py")
    assert set(rls.NULLABLE_STORE_TABLES) == {
        "timeline_events",
        "media_gen_task",
        "media_gen_draft",
        "asset",
    }
    assert rls.NOT_NULL_STORE_TABLES == ("site_seo", "content_draft", "listing")


def test_checkpointer_factory_defaults_to_in_memory():
    reset_checkpointer_cache()
    saver = build_checkpointer()
    assert isinstance(saver, InMemorySaver)
    assert checkpoint_module.settings.database_url.startswith("sqlite")
