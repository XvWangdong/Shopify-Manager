from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP_DIR = tempfile.mkdtemp(prefix="shopify-product-tests-")
_TMP_DB = Path(_TMP_DIR) / "product-test.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB.as_posix()}"
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("INLINE_TASKS", "true")
os.environ.setdefault("DEV_AUTH", "true")
os.environ.setdefault("LLM_STUB", "true")
os.environ.setdefault("SHARED_STORAGE_DIR", str(Path(_TMP_DIR) / "shared-storage"))
os.environ.pop("DEFAULT_SITE_IDS", None)
os.environ["PRODUCT_DB_SCHEMA"] = ""
os.environ["SHARED_DB_SCHEMA"] = ""
os.environ["SHARED_INTERNAL_TOKEN"] = ""

import pytest
from fastapi.testclient import TestClient

from app.adapters.agent_runtime import agent_runtime_stub
from app.adapters.platform import platform_stub
from app.auth import ALL_PERMISSIONS, ActorContext
from app.database import reset_db
from app.main import app


@pytest.fixture(autouse=True)
def reset_state():
    reset_db()
    platform_stub.reset()
    agent_runtime_stub.reset()
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def admin_headers():
    return {}


@pytest.fixture
def other_site_headers():
    return {"X-Site-Ids": "other-store"}


@pytest.fixture
def agent_headers():
    return {"X-Actor-Source": "agent"}


@pytest.fixture
def admin_actor():
    return ActorContext(
        user_id="00000000-0000-0000-0000-000000000001",
        roles=frozenset({"admin"}),
        permissions=ALL_PERMISSIONS,
        source="user",
    )
