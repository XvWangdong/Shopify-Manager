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
from app.shared.models import SharedBase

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
    shared_baseline = _load_migration("0003_shared_baseline.py")
    shared_rls = _load_migration("0004_shared_rls.py")
    shared_contracts = _load_migration("0005_shared_event_contracts_seed.py")
    widen_columns = _load_migration("0006_widen_product_varchar_columns.py")
    assert callable(baseline.upgrade) and callable(baseline.downgrade)
    assert callable(rls.upgrade) and callable(rls.downgrade)
    assert callable(shared_baseline.upgrade) and callable(shared_baseline.downgrade)
    assert callable(shared_rls.upgrade) and callable(shared_rls.downgrade)
    assert callable(shared_contracts.upgrade) and callable(shared_contracts.downgrade)
    assert callable(widen_columns.upgrade) and callable(widen_columns.downgrade)
    assert baseline.revision == "0001_initial_product"
    assert baseline.down_revision is None
    assert rls.revision == "0002_product_rls"
    assert rls.down_revision == baseline.revision
    assert shared_baseline.revision == "0003_shared_baseline"
    assert shared_baseline.down_revision == rls.revision
    assert shared_rls.revision == "0004_shared_rls"
    assert shared_rls.down_revision == shared_baseline.revision
    assert shared_contracts.revision == "0005_shared_event_contracts_seed"
    assert shared_contracts.down_revision == shared_rls.revision
    assert widen_columns.revision == "0006_widen_product_varchar_columns"
    assert widen_columns.down_revision == shared_contracts.revision

    baseline_src = (VERSIONS_DIR / "0001_initial_product.py").read_text(encoding="utf-8")
    assert "import app.models" in baseline_src
    assert "Base.metadata.create_all" in baseline_src
    assert "Base.metadata.drop_all" in baseline_src

    table_names = set(Base.metadata.tables.keys())
    assert {"crawl_task", "candidate", "listing", "site_seo", "content_draft"} <= table_names
    assert {
        "store",
        "dictionary_type",
        "dictionary_item",
        "code_sequence",
        "code_sequence_counter",
        "file_object",
        "file_link",
        "idempotency_record",
        "event_contract",
        "outbox_event",
        "inbox_event",
        "audit_log",
    } <= set(SharedBase.metadata.tables.keys())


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
        assert {
            "crawl_task",
            "candidate",
            "listing",
            "alembic_version",
            "store",
            "dictionary_type",
            "outbox_event",
            "audit_log",
        } <= tables
        with engine.connect() as conn:
            version = conn.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
            assert version == "0006_widen_product_varchar_columns"
            dict_types = conn.exec_driver_sql("SELECT COUNT(*) FROM dictionary_type").scalar_one()
            assert dict_types == 6
            contracts = conn.exec_driver_sql(
                "SELECT COUNT(*) FROM event_contract WHERE status = 'active' AND producer = 'shared'"
            ).scalar_one()
            assert contracts == 5
    finally:
        engine.dispose()

    command.downgrade(cfg, "base")

    engine = create_engine(url, future=True)
    try:
        tables = set(inspect(engine).get_table_names())
        assert "crawl_task" not in tables
        assert "candidate" not in tables
        assert "listing" not in tables
        assert "store" not in tables
        assert "outbox_event" not in tables
    finally:
        engine.dispose()


def test_product_varchar_columns_fit_valid_values():
    from app.models import CrawlTask, CrawlTemplate, Listing, ListingPublishRecord

    assert CrawlTask.__table__.c.dedupe_scope.type.length >= len("candidate_pool_and_batch")
    assert CrawlTemplate.__table__.c.dedupe_scope.type.length >= len("candidate_pool_and_batch")
    assert Listing.__table__.c.status.type.length >= len("awaiting_approval")
    assert Listing.__table__.c.previous_status.type.length >= len("awaiting_approval")
    assert ListingPublishRecord.__table__.c.status.type.length >= len("awaiting_approval")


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

    shared_source = (VERSIONS_DIR / "0004_shared_rls.py").read_text(encoding="utf-8")
    assert "ENABLE ROW LEVEL SECURITY" in shared_source
    assert "DISABLE ROW LEVEL SECURITY" in shared_source
    assert "current_setting('app.site_scope'" in shared_source
    assert "current_setting('app.domain'" in shared_source
    assert "DROP POLICY IF EXISTS" in shared_source
    assert "store_id IS NULL" in shared_source
    for table in ("store", "file_object", "file_link", "outbox_event", "inbox_event", "audit_log"):
        assert table in shared_source
    assert "postgresql" in shared_source


def test_checkpointer_factory_defaults_to_in_memory():
    reset_checkpointer_cache()
    saver = build_checkpointer()
    assert isinstance(saver, InMemorySaver)
    assert checkpoint_module.settings.database_url.startswith("sqlite")
