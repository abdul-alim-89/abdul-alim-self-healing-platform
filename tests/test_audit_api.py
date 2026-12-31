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
def admin_client(client, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: SimpleNamespace(
            id=1,
            role="admin",
            is_active=True,
        ),
    )
    return client


def test_get_audit_logs_success(admin_client, monkeypatch):
    from app.api.v1 import audit

    expected_response = {
        "total": 1,
        "page": 1,
        "page_size": 20,
        "items": [
            {
                "id": 1,
                "request_id": "req-123",
                "actor": "admin",
                "tool": "patch_approval",
                "arguments_hash": "a" * 64,
                "result": "success",
                "duration_ms": 120,
                "created_at": "2026-12-31T10:00:00Z",
            }
        ],
    }

    monkeypatch.setattr(
        audit,
        "get_audit_logs",
        lambda db, page, page_size: expected_response,
    )

    response = admin_client.get("/api/v1/audit")

    assert response.status_code == 200
    assert response.json() == expected_response


def test_get_audit_logs_empty(admin_client, monkeypatch):
    from app.api.v1 import audit

    expected_response = {
        "total": 0,
        "page": 1,
        "page_size": 20,
        "items": [],
    }

    monkeypatch.setattr(
        audit,
        "get_audit_logs",
        lambda db, page, page_size: expected_response,
    )

    response = admin_client.get("/api/v1/audit")

    assert response.status_code == 200
    assert response.json() == expected_response


def test_get_audit_logs_unauthorized(client):
    response = client.get("/api/v1/audit")

    assert response.status_code == 401


def test_get_audit_logs_forbidden(client, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: SimpleNamespace(
            id=2,
            role="developer",
            is_active=True,
        ),
    )

    response = client.get("/api/v1/audit")

    assert response.status_code == 403