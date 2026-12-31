from datetime import datetime, timezone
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

    app.dependency_overrides.clear()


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


def test_get_failure_detail_not_found(developer_client, monkeypatch):
    from app.api.v1 import failures

    monkeypatch.setattr(
        failures,
        "get_failure",
        lambda db, failure_id: None,
    )

    response = developer_client.get("/api/v1/failures/999")

    assert response.status_code == 404


def test_get_failure_detail_without_investigation(
    developer_client,
    monkeypatch,
):
    from app.api.v1 import failures

    failure = SimpleNamespace(
        id=1,
        repo="owner/repo",
        commit_sha="abcdef1234567",
        fingerprint="a" * 64,
        error_type="AssertionError",
        file="tests/test_example.py",
        line=25,
        status="new",
        seen_count=1,
        created_at=datetime.now(timezone.utc),
    )

    monkeypatch.setattr(
        failures,
        "get_failure",
        lambda db, failure_id: failure,
    )
    monkeypatch.setattr(
        failures,
        "get_investigations_for_failure",
        lambda db, failure_id: [],
    )

    response = developer_client.get("/api/v1/failures/1")

    assert response.status_code == 200

    data = response.json()

    assert data["id"] == "1"
    assert data["file_path"] == "tests/test_example.py"
    assert data["evidence"] == {}
    assert data["history"] == []
    assert data["error_message"] == (
        "No error message was stored for this failure."
    )


def test_get_failure_detail_unauthorized(client):
    response = client.get("/api/v1/failures/1")

    assert response.status_code == 401

def test_get_failure_detail_with_investigation_history(
    developer_client,
    monkeypatch,
):
    from app.api.v1 import failures

    now = datetime.now(timezone.utc)

    failure = SimpleNamespace(
        id=1,
        repo="owner/repo",
        commit_sha="abcdef1234567",
        fingerprint="a" * 64,
        error_type="AssertionError",
        file="tests/test_example.py",
        line=25,
        status="investigating",
        seen_count=2,
        created_at=now,
    )

    investigations = [
        SimpleNamespace(
            id=10,
            status="completed",
            category="validation",
            cause="Invalid input validation",
            evidence={"rule": "required_field"},
            created_at=now,
        ),
        SimpleNamespace(
            id=11,
            status="running",
            category="validation",
            cause="Checking validation logic",
            evidence={"file": "app/validators.py"},
            created_at=now,
        ),
    ]

    monkeypatch.setattr(
        failures,
        "get_failure",
        lambda db, failure_id: failure,
    )

    monkeypatch.setattr(
        failures,
        "get_investigations_for_failure",
        lambda db, failure_id: investigations,
    )

    response = developer_client.get("/api/v1/failures/1")

    assert response.status_code == 200

    data = response.json()

    assert data["error_message"] == "Checking validation logic"
    assert data["evidence"] == {"file": "app/validators.py"}
    assert len(data["history"]) == 2
    assert data["history"][0]["id"] == "10"
    assert data["history"][1]["id"] == "11"

def test_get_failure_detail_forbidden(client, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: SimpleNamespace(
            id=2,
            role="admin",
            is_active=True,
        ),
    )

    response = client.get("/api/v1/failures/1")

    assert response.status_code == 403


def test_get_failures_with_filters(developer_client, monkeypatch):
    from app.api.v1 import failures

    expected_failure = SimpleNamespace(
        id=1,
        repo="owner/repo",
        commit_sha="abcdef1234567",
        fingerprint="a" * 64,
        error_type="ValueError",
        file="app/example.py",
        line=20,
        status="new",
        seen_count=2,
        created_at=datetime.now(timezone.utc),
    )

    captured = {}

    def fake_list_failures(**kwargs):
        captured.update(kwargs)
        return [expected_failure], 1

    monkeypatch.setattr(
        failures,
        "list_failures",
        fake_list_failures,
    )

    response = developer_client.get(
        "/api/v1/failures",
        params={
            "category": "validation",
            "date_from": "2026-12-01",
            "date_to": "2026-12-31",
            "status": "new",
            "repo": "owner/repo",
            "page": 1,
            "page_size": 10,
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert len(response.json()["items"]) == 1
    assert captured["category"] == "validation"
    assert captured["date_from"].isoformat() == "2026-12-01"
    assert captured["date_to"].isoformat() == "2026-12-31"
    assert captured["status_filter"] == "new"
    assert captured["repo"] == "owner/repo"


def test_get_failures_invalid_date_range(developer_client):
    response = developer_client.get(
        "/api/v1/failures",
        params={
            "date_from": "2026-12-31",
            "date_to": "2026-12-01",
        },
    )

    assert response.status_code == 422