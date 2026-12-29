from __future__ import annotations

import os

from celery import Celery
from celery.schedules import crontab


def _env_flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


broker_url = (
    os.getenv("CELERY_BROKER_URL")
    or os.getenv("RABBITMQ_URL")
    or "memory://"
)
result_backend = os.getenv("CELERY_RESULT_BACKEND") or "cache+memory://"

celery_app = Celery("shopify_product", broker=broker_url, backend=result_backend)

celery_app.conf.update(
    task_default_queue="agent.default",
    task_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_routes={
        "product.crawl.process": {"queue": "product.crawl"},
        "product.media.process": {"queue": "product.media"},
        "product.listing.process": {"queue": "product.listing"},
        "product.outbox.dispatch": {"queue": "product.maintenance"},
        "shared.outbox.relay": {"queue": "shared.events"},
        "shared.retention.cleanup": {"queue": "shared.maintenance"},
    },
    beat_schedule={
        "shared-outbox-relay": {
            "task": "shared.outbox.relay",
            "schedule": 30.0,
            "options": {"queue": "shared.events"},
        },
        "shared-retention-cleanup": {
            "task": "shared.retention.cleanup",
            "schedule": crontab(minute=0, hour=3),
            "options": {"queue": "shared.maintenance"},
        },
    },
    task_always_eager=_env_flag("CELERY_TASK_ALWAYS_EAGER") or _env_flag("INLINE_TASKS"),
    task_eager_propagates=True,
)

celery_app.autodiscover_tasks(["app.workers"], related_name="tasks")

import app.workers.tasks  # noqa: E402,F401
