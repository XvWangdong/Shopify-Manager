from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Load backend/.env if present (keys stay in local env, never committed).
load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "dev")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./product.db")
    db_schema: str | None = os.getenv("PRODUCT_DB_SCHEMA") or None
    inline_tasks: bool = os.getenv("INLINE_TASKS", "true").lower() in {"1", "true", "yes"}
    dev_auth: bool = os.getenv("DEV_AUTH", "true").lower() in {"1", "true", "yes"}
    default_site_ids: str = os.getenv("DEFAULT_SITE_IDS", "")
    crawler_timeout_s: int = int(os.getenv("CRAWLER_TIMEOUT_S", "10"))
    llm_stub: bool = os.getenv("LLM_STUB", "true").lower() in {"1", "true", "yes"}
    postgres_checkpointer: bool = os.getenv("LANGGRAPH_POSTGRES_CHECKPOINTER", "false").lower() in {"1", "true", "yes"}
    postgres_checkpointer_schema: str = os.getenv("LANGGRAPH_CHECKPOINTER_SCHEMA", "")


settings = Settings()
