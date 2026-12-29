from __future__ import annotations

from sqlalchemy import create_engine, inspect, text

from app.database import init_db, reset_db
from app.shared.models import (
    AuditLog,
    CodeSequence,
    CodeSequenceCounter,
    DictionaryItem,
    DictionaryType,
    EventContract,
    FileLink,
    FileObject,
    IdempotencyRecord,
    InboxEvent,
    OutboxEvent,
    SharedBase,
    Store,
)
from app.shared.seed import seed_shared_defaults

EXPECTED_TABLES = {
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
}


def test_shared_metadata_contains_tables_and_constraints():
    assert EXPECTED_TABLES == set(SharedBase.metadata.tables.keys())
    assert Store.__table__.c.code.unique
    assert OutboxEvent.__table__.c.event_id.unique
    assert OutboxEvent.__table__.c.idempotency_key.unique
    imm = {tuple(c.name for c in uc.columns) for uc in DictionaryItem.__table__.constraints if hasattr(uc, "columns") and hasattr(uc, "name") and uc.name and uc.name.startswith("uq_")}
    assert ("type_id", "code") in imm
    seq_unique = {tuple(c.name for c in uc.columns) for uc in CodeSequence.__table__.constraints if getattr(uc, "name", "") == "uq_code_sequence_domain_type"}
    assert ("domain", "code_type") in seq_unique
    counter_unique = {tuple(c.name for c in uc.columns) for uc in CodeSequenceCounter.__table__.constraints if getattr(uc, "name", "") == "uq_code_sequence_counter_scope"}
    assert ("sequence_id", "scope_key") in counter_unique
    link_unique = {tuple(c.name for c in uc.columns) for uc in FileLink.__table__.constraints if getattr(uc, "name", "") == "uq_file_link_entity"}
    assert ("file_id", "domain", "entity_type", "entity_id", "role") in link_unique
    idem_unique = {tuple(c.name for c in uc.columns) for uc in IdempotencyRecord.__table__.constraints if getattr(uc, "name", "") == "uq_idempotency_operation_actor_key"}
    assert ("operation", "actor_key", "idempotency_key") in idem_unique
    contract_unique = {tuple(c.name for c in uc.columns) for uc in EventContract.__table__.constraints if getattr(uc, "name", "") == "uq_event_contract_type_version"}
    assert ("event_type", "schema_version") in contract_unique
    inbox_unique = {tuple(c.name for c in uc.columns) for uc in InboxEvent.__table__.constraints if getattr(uc, "name", "") == "uq_inbox_event_consumer_event"}
    assert ("consumer", "event_id") in inbox_unique


def test_init_reset_and_seed_are_idempotent():
    reset_db()
    engine = __import__("app.database", fromlist=["engine"]).engine
    tables = set(inspect(engine).get_table_names())
    assert EXPECTED_TABLES <= tables
    with engine.connect() as conn:
        types = conn.execute(text("select count(*) from dictionary_type")).scalar_one()
        items = conn.execute(text("select count(*) from dictionary_item")).scalar_one()
        seqs = conn.execute(text("select count(*) from code_sequence")).scalar_one()
    assert types == 6
    assert seqs == 7
    assert items >= 20
    init_db()
    init_db()
    with engine.begin() as conn:
        seed_shared_defaults(conn)
        after_types = conn.execute(text("select count(*) from dictionary_type")).scalar_one()
        after_items = conn.execute(text("select count(*) from dictionary_item")).scalar_one()
        after_seqs = conn.execute(text("select count(*) from code_sequence")).scalar_one()
    assert (after_types, after_items, after_seqs) == (types, items, seqs)


def test_shared_models_minimal_smoke_and_constraints(tmp_path):
    from datetime import datetime, timedelta, timezone

    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import Session

    from app.database import SessionLocal, reset_db

    reset_db()
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        store = Store(code="S01", name="S01 美国站", created_by="tester", updated_by="tester")
        db.add(store)
        db.flush()
        dtype = db.query(DictionaryType).filter_by(code="currency").one()
        item = DictionaryItem(type_id=dtype.id, code="ZZZ", label="测试", created_by="tester", updated_by="tester")
        db.add(item)
        seq = db.query(CodeSequence).filter_by(domain="product", code_type="spu").one()
        counter = CodeSequenceCounter(sequence_id=seq.id, scope_key="smoke", next_value=10)
        db.add(counter)
        file_obj = FileObject(
            store_id=store.id, is_shared=False, source_domain="product", purpose="product_upload",
            bucket="shared", object_key="tmp/x", filename="a.png", mime_type="image/png", size_bytes=3,
        )
        db.add(file_obj)
        db.flush()
        db.add(FileLink(file_id=file_obj.id, store_id=store.id, domain="product", entity_type="spu", entity_id="spu-1"))
        contract = EventContract(
            event_type="shared.test.smoke", schema_version=1, producer="shared", aggregate_type="test",
            payload_schema={"type": "object"}, owner="Shared",
        )
        db.add(contract)
        db.add(IdempotencyRecord(
            operation="op", actor_key="user:1", idempotency_key="k1", request_hash="hash",
            expires_at=now + timedelta(hours=1),
        ))
        db.add(OutboxEvent(
            event_id="evt_smoke", event_type="shared.test.smoke", producer="shared",
            aggregate_type="test", aggregate_id="1", idempotency_key="shared.test.smoke:1:v1",
        ))
        db.add(InboxEvent(consumer_domain="platform", consumer="platform.smoke", event_id="evt_smoke", event_type="shared.test.smoke"))
        db.add(AuditLog(actor_type="user", actor_id="u1", action="shared.test.smoke", resource_type="test", resource_id="1"))
        db.commit()
        assert db.query(FileLink).count() == 1
    finally:
        db.close()

    db = SessionLocal()
    try:
        try:
            db.add(FileObject(
                store_id="store-1", is_shared=True, source_domain="shared", purpose="other",
                bucket="shared", object_key="tmp/bad", filename="b.png", mime_type="image/png", size_bytes=1,
            ))
            db.commit()
            raise AssertionError("expected integrity error for shared+store_id")
        except IntegrityError:
            db.rollback()
        try:
            db.add(InboxEvent(consumer_domain="platform", consumer="platform.smoke", event_id="evt_smoke", event_type="shared.test.smoke"))
            db.commit()
            raise AssertionError("expected duplicate inbox integrity error")
        except IntegrityError:
            db.rollback()
    finally:
        db.close()
