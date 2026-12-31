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


def test_get_job_status_success(developer_client, monkeypatch):
    from app.api.v1 import jobs

    now = datetime.now(timezone.utc)

    expected_job = SimpleNamespace(
        id=1,
        investigation_id=10,
        status="completed",
        progress=100,
        message="Investigation completed.",
        created_at=now,
        updated_at=now,
    )

    monkeypatch.setattr(
        jobs,
        "get_job",
        lambda db, job_id: expected_job,
    )

    response = developer_client.get("/api/v1/jobs/1")

    assert response.status_code == 200
    assert response.json()["id"] == 1
    assert response.json()["status"] == "completed"


def test_get_job_status_not_found(developer_client, monkeypatch):
    from app.api.v1 import jobs

    monkeypatch.setattr(
        jobs,
        "get_job",
        lambda db, job_id: None,
    )

    response = developer_client.get("/api/v1/jobs/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "Job not found."


def test_get_job_status_unauthorized(client):
    response = client.get("/api/v1/jobs/1")

    assert response.status_code == 401


def test_get_job_status_forbidden(client, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: SimpleNamespace(
            id=2,
            role="admin",
            is_active=True,
        ),
    )

    response = client.get("/api/v1/jobs/1")

    assert response.status_code == 403


def test_get_job_status_invalid_id(developer_client):
    response = developer_client.get("/api/v1/jobs/invalid")

    assert response.status_code == 422