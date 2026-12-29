from __future__ import annotations

from kombu import Connection, Exchange, Queue

from app.config import settings
from app.shared.adapters.broker import publish_event_broker
from app.shared.workers.relay import publish_event_default


def _queue(conn: Connection, exchange_name: str, routing_key: str):
    exchange = Exchange(exchange_name, type="topic", durable=True)
    queue = Queue(f"{exchange_name}.q", exchange, routing_key=routing_key)(conn.channel())
    queue.declare()
    return queue


def test_publish_event_broker_routes_with_event_type():
    env = {
        "event_id": "evt_broker_1",
        "event_type": "shared.file.ready",
        "schema_version": 1,
        "producer": "shared",
        "aggregate_type": "file",
        "aggregate_id": "f1",
        "payload": {"file_id": "f1"},
    }
    conn = Connection("memory://")
    try:
        queue = _queue(conn, "test.shared.events", "shared.file.ready")
        publish_event_broker(env, broker_url="memory://", exchange="test.shared.events", connection=conn)
        message = queue.get(no_ack=True)
        assert message is not None
        assert message.payload == env
    finally:
        conn.release()


def test_publish_event_default_selects_broker_when_configured():
    env = {
        "event_id": "evt_broker_default",
        "event_type": "shared.dictionary.updated",
        "payload": {},
    }
    conn = Connection("memory://")
    original_url = settings.shared_event_broker_url
    original_exchange = settings.shared_event_broker_exchange
    try:
        object.__setattr__(settings, "shared_event_broker_url", "memory://")
        object.__setattr__(settings, "shared_event_broker_exchange", "test.shared.default")
        queue = _queue(conn, "test.shared.default", "shared.dictionary.updated")
        publish_event_default(env)
        message = queue.get(no_ack=True)
        assert message is not None
        assert message.payload == env
    finally:
        object.__setattr__(settings, "shared_event_broker_url", original_url)
        object.__setattr__(settings, "shared_event_broker_exchange", original_exchange)
        conn.release()
