from __future__ import annotations

import os
import threading
import uuid

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from app.database import utcnow
from app.shared.models import SharedBase, Store
from app.shared.services.outbox import emit_event
from app.shared.workers.relay import relay_pending_outbox

PG_URL = os.getenv("SHARED_PG_TEST_URL", "").strip()

pytestmark = pytest.mark.skipif(
    not PG_URL,
    reason="set SHARED_PG_TEST_URL to a disposable PostgreSQL database to run shared PG integration tests",
)


def _engine(schema: str):
    url = PG_URL
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://") :]
    engine = create_engine(url, future=True)

    @event.listens_for(engine, "connect")
    def _set_search_path(dbapi_conn, _record):
        cursor = dbapi_conn.cursor()
        cursor.execute(f'SET search_path TO "{schema}"')
        cursor.close()

    return engine


def test_postgres_rls_enforces_site_scope_and_producer_domain():
    suffix = uuid.uuid4().hex[:8]
    role = f"shared_test_role_{suffix}"
    admin = _engine("public")
    schema = f"shared_test_{suffix}"
    engine = None
    try:
        with admin.connect() as probe:
            superuser = probe.execute(text("SELECT current_setting('is_superuser')")).scalar()
        if superuser != "on":
            pytest.skip("PostgreSQL role must be superuser to create/drop test role")
        with admin.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
            conn.execute(text(f'CREATE ROLE "{role}" LOGIN PASSWORD \'test\' NOSUPERUSER'))
            conn.execute(text(f'GRANT USAGE ON SCHEMA "{schema}" TO "{role}"'))
        engine = _engine(schema)
        SharedBase.metadata.create_all(engine)
        with engine.begin() as conn:
            conn.execute(text(f'GRANT SELECT, INSERT ON store TO "{role}"'))
            conn.execute(text(f'GRANT SELECT, INSERT ON outbox_event TO "{role}"'))
            for table, expr in (
                (
                    "store",
                    "current_setting('app.site_scope', true) = '*' OR "
                    "id = ANY(string_to_array(current_setting('app.site_scope', true), ','))",
                ),
                (
                    "outbox_event",
                    "producer = current_setting('app.domain', true)",
                ),
            ):
                conn.execute(text(f'ALTER TABLE "{schema}"."{table}" ENABLE ROW LEVEL SECURITY'))
                conn.execute(text(f'ALTER TABLE "{schema}"."{table}" FORCE ROW LEVEL SECURITY'))
                conn.execute(
                    text(
                        f'CREATE POLICY shared_tenant_isolation ON "{schema}"."{table}" '
                        f"FOR ALL USING ({expr}) WITH CHECK ({expr})"
                    )
                )
        admin_session = Session(bind=engine)
        try:
            admin_session.add_all(
                [
                    Store(id="store-a", code="SA", name="Store A", platform="shopify", timezone="UTC", currency="USD"),
                    Store(id="store-b", code="SB", name="Store B", platform="shopify", timezone="UTC", currency="USD"),
                ]
            )
            admin_session.commit()
            emit_event(
                admin_session,
                event_type="custom.pg.demo_created",
                producer="product",
                aggregate_type="demo",
                aggregate_id="1",
                payload={},
            )
            emit_event(
                admin_session,
                event_type="custom.pg.demo_created",
                producer="shared",
                aggregate_type="demo",
                aggregate_id="2",
                payload={},
            )
            admin_session.commit()
        finally:
            admin_session.close()

        with engine.connect() as conn:
            with conn.begin():
                conn.execute(text(f'GRANT SELECT ON "{schema}".store TO "{role}"'))
            conn.execute(text(f'SET ROLE "{role}"'))
            try:
                with conn.begin():
                    conn.execute(text("SELECT set_config('app.site_scope', 'store-a', true)"))
                    conn.execute(text("SELECT set_config('app.domain', 'product', true)"))
                    stores = conn.execute(text("SELECT id FROM store ORDER BY id")).scalars().all()
                    assert stores == ["store-a"]
                    producers = conn.execute(text("SELECT DISTINCT producer FROM outbox_event")).scalars().all()
                    assert producers == ["product"]
                with conn.begin():
                    conn.execute(text("SELECT set_config('app.site_scope', '*', true)"))
                    conn.execute(text("SELECT set_config('app.domain', 'shared', true)"))
                    stores = conn.execute(text("SELECT id FROM store ORDER BY id")).scalars().all()
                    assert stores == ["store-a", "store-b"]
                    producers = conn.execute(text("SELECT DISTINCT producer FROM outbox_event")).scalars().all()
                    assert producers == ["shared"]
            finally:
                conn.execute(text("RESET ROLE"))
    finally:
        if engine is not None:
            engine.dispose()
        with admin.begin() as conn:
            try:
                conn.execute(text(f'DROP OWNED BY "{role}"'))
                conn.execute(text(f'DROP ROLE IF EXISTS "{role}"'))
            except Exception:  # noqa: BLE001
                pass
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin.dispose()


def test_postgres_concurrent_relay_claims_each_event_once():
    suffix = uuid.uuid4().hex[:8]
    admin = _engine("public")
    schema = f"shared_test_{suffix}"
    engine = None
    try:
        with admin.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = _engine(schema)
        SharedBase.metadata.create_all(engine)
        session = Session(bind=engine)
        try:
            for idx in range(4):
                emit_event(
                    session,
                    event_type="custom.pg.concurrent_event",
                    producer="shared",
                    aggregate_type="demo",
                    aggregate_id=str(idx),
                    payload={"idx": idx},
                )
            session.commit()
        finally:
            session.close()

        published: list[str] = []
        lock = threading.Lock()
        barrier = threading.Barrier(2)
        results: list[dict[str, int]] = []
        errors: list[Exception] = []

        def publisher(envelope: dict) -> None:
            with lock:
                published.append(envelope["event_id"])

        def worker() -> None:
            try:
                barrier.wait(timeout=10)
                result = relay_pending_outbox(
                    limit=10,
                    publisher=publisher,
                    now=utcnow(),
                    session_factory=lambda: Session(bind=engine),
                )
                with lock:
                    results.append(result)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(exc)

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)
        assert not errors, errors
        assert len(published) == 4 and len(set(published)) == 4
        assert sum(item["fetched"] for item in results) == 4
        assert sum(item["published"] for item in results) == 4
    finally:
        if engine is not None:
            engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
        admin.dispose()
