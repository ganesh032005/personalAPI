"""Shared fixtures.

Each test gets a fresh app and database. Tests run on a temporary SQLite file by
default; set TEST_DATABASE_URL (e.g. a PostgreSQL URL) to run them elsewhere.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.database import Base, make_engine
from app.main import create_app
from app.services import github

CONTENT = Path(__file__).resolve().parent.parent / "content"
API_KEY = "test-api-key"
PASSWORD = "correct horse battery staple"


@pytest.fixture
def make_client(tmp_path):
    clients: list[TestClient] = []
    db_url = os.environ.get("TEST_DATABASE_URL")
    if db_url:  # shared server database: start from empty tables
        engine = make_engine(db_url)
        Base.metadata.drop_all(engine)
        engine.dispose()

    def factory(**overrides) -> TestClient:
        content_dir = tmp_path / "content"
        if not content_dir.exists():
            shutil.copytree(CONTENT, content_dir)
        values = dict(
            database_url=db_url or f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
            content_dir=content_dir,
            frontend_dist=tmp_path / "no-frontend",
            api_key=API_KEY,
            admin_password=PASSWORD,
            secret_key="test-secret-key-that-is-long-enough-for-hs256",
            anthropic_api_key=None,
            github_token=None,
            github_username=None,
        )
        values.update(overrides)
        settings = Settings(_env_file=None, **values)
        client = TestClient(create_app(settings))
        client.__enter__()  # run startup (create tables, seed)
        clients.append(client)
        return client

    yield factory
    for c in clients:
        c.__exit__(None, None, None)
    github.clear_cache()


@pytest.fixture
def client(make_client) -> TestClient:
    return make_client()


@pytest.fixture
def key_headers() -> dict:
    return {"X-API-Key": API_KEY}


@pytest.fixture
def auth_headers(client) -> dict:
    r = client.post("/api/auth/login", json={"password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
