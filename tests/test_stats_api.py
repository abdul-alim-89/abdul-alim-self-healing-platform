from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.database import get_db
from app.main import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_db,
        lambda: None,
    )

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def developer_client(client, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: SimpleNamespace(
            id=1,
            role="developer",
            is_active=True,
        ),
    )
    return client


def test_get_failure_stats_success(developer_client, monkeypatch):
    from app.api.v1 import stats

    expected_response = {
        "total_failures": 10,
        "failures_by_status": {
            "new": 5,
            "investigating": 3,
            "rejected": 2,
        },
        "failures_by_category": {
            "validation": 4,
            "database": 3,
            "network": 2,
            "uncategorized": 1,
        },
    }

    monkeypatch.setattr(
        stats,
        "get_failure_stats",
        lambda db: expected_response,
    )

    response = developer_client.get("/api/v1/stats")

    assert response.status_code == 200
    assert response.json() == expected_response


def test_get_failure_stats_empty(developer_client, monkeypatch):
    from app.api.v1 import stats

    expected_response = {
        "total_failures": 0,
        "failures_by_status": {},
        "failures_by_category": {},
    }

    monkeypatch.setattr(
        stats,
        "get_failure_stats",
        lambda db: expected_response,
    )

    response = developer_client.get("/api/v1/stats")

    assert response.status_code == 200
    assert response.json() == expected_response


def test_get_failure_stats_unauthorized(client):
    response = client.get("/api/v1/stats")

    assert response.status_code == 401


def test_get_failure_stats_forbidden(client, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: SimpleNamespace(
            id=2,
            role="admin",
            is_active=True,
        ),
    )

    response = client.get("/api/v1/stats")

    assert response.status_code == 403