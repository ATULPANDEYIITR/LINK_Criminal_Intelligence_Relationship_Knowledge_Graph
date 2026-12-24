"""Shared API test fixtures."""
from __future__ import annotations
from collections.abc import Iterator
import pytest
from fastapi.testclient import TestClient
from link_graph.app import create_app
from link_graph.config import Settings

@pytest.fixture
def settings(tmp_path):
    return Settings(environment="test", database_path=str(tmp_path / "link-test.sqlite3"), api_key="test-api-key-that-is-long-enough-for-tests", allowed_origins=(), seed_demo=False)

@pytest.fixture
def client(settings) -> Iterator[TestClient]:
    application = create_app(settings)
    with TestClient(application) as test_client:
        yield test_client

@pytest.fixture
def auth_headers(settings):
    return {"Authorization": f"Bearer {settings.api_key}"}
