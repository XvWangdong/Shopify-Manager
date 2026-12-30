from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

# Load backend/.env if present (keys stay in local env, never committed).
load_dotenv()

_DEFAULT_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./product.db")


def _default_shared_db_schema() -> str | None:
    explicit = os.getenv("SHARED_DB_SCHEMA")
    if explicit:
        return explicit
    if _DEFAULT_DATABASE_URL.startswith(("postgresql", "postgres")):
        return "shared"
    return None


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "dev")
    database_url: str = _DEFAULT_DATABASE_URL
    db_schema: str | None = os.getenv("PRODUCT_DB_SCHEMA") or None
    shared_db_schema: str | None = field(default_factory=_default_shared_db_schema)
    inline_tasks: bool = os.getenv("INLINE_TASKS", "true").lower() in {"1", "true", "yes"}
    dev_auth: bool = os.getenv("DEV_AUTH", "true").lower() in {"1", "true", "yes"}
    default_site_ids: str = os.getenv("DEFAULT_SITE_IDS", "")
    crawler_timeout_s: int = int(os.getenv("CRAWLER_TIMEOUT_S", "10"))
    llm_stub: bool = os.getenv("LLM_STUB", "true").lower() in {"1", "true", "yes"}
    llm_base_url: str = os.getenv("LLM_BASE_URL") or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
    llm_api_key: str = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
    llm_timeout_s: int = int(os.getenv("LLM_TIMEOUT_S", "60"))
    llm_page_text_limit: int = int(os.getenv("LLM_PAGE_TEXT_LIMIT", "12000"))
    postgres_checkpointer: bool = os.getenv("LANGGRAPH_POSTGRES_CHECKPOINTER", "false").lower() in {"1", "true", "yes"}
    postgres_checkpointer_schema: str = os.getenv("LANGGRAPH_CHECKPOINTER_SCHEMA", "")
    shared_storage_provider: str = os.getenv("SHARED_STORAGE_PROVIDER", "local").strip().lower()
    shared_storage_dir: str = os.getenv("SHARED_STORAGE_DIR", "./shared_storage")
    shared_storage_bucket: str = os.getenv("SHARED_STORAGE_BUCKET", "shared")
    shared_storage_region: str = os.getenv("SHARED_STORAGE_REGION", "")
    shared_storage_endpoint_url: str = os.getenv("SHARED_STORAGE_ENDPOINT_URL", "")
    shared_storage_access_key: str = os.getenv("SHARED_STORAGE_ACCESS_KEY", "")
    shared_storage_secret_key: str = os.getenv("SHARED_STORAGE_SECRET_KEY", "")
    shared_storage_force_path_style: bool = os.getenv("SHARED_STORAGE_FORCE_PATH_STYLE", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    shared_internal_token: str = os.getenv("SHARED_INTERNAL_TOKEN", "")
    shared_event_publish_url: str = os.getenv("SHARED_EVENT_PUBLISH_URL", "")
    shared_event_broker_url: str = os.getenv("SHARED_EVENT_BROKER_URL", "")
    shared_event_broker_exchange: str = os.getenv("SHARED_EVENT_BROKER_EXCHANGE", "shared.events")
    shared_event_broker_routing_key: str = os.getenv("SHARED_EVENT_BROKER_ROUTING_KEY", "")
    shared_retention_outbox_published_days: int = int(
        os.getenv("SHARED_RETENTION_OUTBOX_PUBLISHED_DAYS", "14")
    )
    shared_retention_outbox_dead_days: int = int(
        os.getenv("SHARED_RETENTION_OUTBOX_DEAD_DAYS", "90")
    )
    shared_retention_inbox_days: int = int(os.getenv("SHARED_RETENTION_INBOX_DAYS", "60"))
    shared_retention_inbox_dead_days: int = int(
        os.getenv("SHARED_RETENTION_INBOX_DEAD_DAYS", "90")
    )
    shared_retention_file_deleted_days: int = int(
        os.getenv("SHARED_RETENTION_FILE_DELETED_DAYS", "7")
    )


settings = Settings()
