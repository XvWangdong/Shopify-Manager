from __future__ import annotations

from kombu import Connection, Exchange

from app.config import settings


def publish_event_broker(
    envelope: dict,
    *,
    broker_url: str | None = None,
    exchange: str | None = None,
    exchange_type: str = "topic",
    routing_key: str | None = None,
    connection: Connection | None = None,
) -> None:
    url = broker_url or settings.shared_event_broker_url
    if not url:
        raise ValueError("shared event broker url is not configured")
    exchange_name = exchange or settings.shared_event_broker_exchange
    if not exchange_name:
        raise ValueError("shared event broker exchange is not configured")
    routing = routing_key or settings.shared_event_broker_routing_key or envelope.get("event_type") or "shared.event"
    topic = Exchange(exchange_name, type=exchange_type, durable=True)
    owns_connection = connection is None
    conn = connection or Connection(url)
    try:
        producer = conn.Producer(serializer="json")
        producer.publish(
            envelope,
            exchange=topic,
            routing_key=routing,
            declare=[topic],
            retry=False,
        )
    finally:
        if owns_connection:
            conn.release()
