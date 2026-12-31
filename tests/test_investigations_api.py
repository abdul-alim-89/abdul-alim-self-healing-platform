from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.auth.dependencies import get_current_user
from app.models import User
from app.database import get_db
from app.api.v1 import failures as failures_api


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def developer_user():
    return User(
        id=1,
        username="test_developer",
        password_hash="fake_hash",
        role="developer",
        is_active=True,
    )


@pytest.fixture
def reviewer_user():
    return User(
        id=2,
        username="test_reviewer",
        password_hash="fake_hash",
        role="reviewer",
        is_active=True,
    )


@pytest.fixture
def mock_db():
    return MagicMock()

@pytest.fixture
def developer_client(client, developer_user, mock_db):
    app.dependency_overrides[get_current_user] = lambda: developer_user
    app.dependency_overrides[get_db] = lambda: mock_db

    yield client

    app.dependency_overrides.clear()

def test_investigation_returns_404_for_missing_failure(
    developer_client,
    mock_db,
    monkeypatch,
):
    monkeypatch.setattr(
        failures_api,
        "get_job_by_idempotency_key",
        lambda db, key: None,
    )

    mock_db.get.return_value = None

    response = developer_client.post(
        "/api/v1/failures/999999/investigate",
        headers={"Idempotency-Key": "missing-failure-test"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Failure not found."

def test_investigation_returns_422_without_idempotency_key(
    developer_client,
):
    response = developer_client.post(
        "/api/v1/failures/1/investigate",
    )

    assert response.status_code == 422

@pytest.fixture
def reviewer_client(client, reviewer_user, mock_db):
    app.dependency_overrides[get_current_user] = lambda: reviewer_user
    app.dependency_overrides[get_db] = lambda: mock_db

    yield client

    app.dependency_overrides.clear()


def test_reviewer_cannot_start_investigation(reviewer_client):
    response = reviewer_client.post(
        "/api/v1/failures/1/investigate",
        headers={"Idempotency-Key": "reviewer-test"},
    )

    assert response.status_code == 403

def test_unauthenticated_user_cannot_start_investigation(client):
    response = client.post(
        "/api/v1/failures/1/investigate",
        headers={"Idempotency-Key": "unauthorized-test"},
    )

    assert response.status_code == 401

def test_investigation_creates_job_and_dispatches_task(
    developer_client,
    mock_db,
    monkeypatch,
):
    failure = MagicMock(id=1)
    investigation = MagicMock(id=10)
    job = MagicMock(id=20)

    monkeypatch.setattr(
        failures_api,
        "get_job_by_idempotency_key",
        lambda db, key: None,
    )
    monkeypatch.setattr(
        failures_api,
        "create_investigation",
        lambda db, failure_id: investigation,
    )
    monkeypatch.setattr(
        failures_api,
        "create_job",
        lambda **kwargs: job,
    )

    dispatch_mock = MagicMock()
    monkeypatch.setattr(
        failures_api.investigate_failure,
        "apply_async",
        dispatch_mock,
    )

    mock_db.get.return_value = failure

    response = developer_client.post(
        "/api/v1/failures/1/investigate",
        headers={"Idempotency-Key": "success-test-001"},
    )

    assert response.status_code == 202
    assert response.json() == {
        "failure_id": 1,
        "job_id": 20,
        "status": "pending",
    }

    assert mock_db.commit.call_count == 2
    dispatch_mock.assert_called_once()

def test_duplicate_idempotency_key_returns_existing_job(
    developer_client,
    mock_db,
    monkeypatch,
):
    existing_job = MagicMock(
        id=20,
        investigation_id=10,
        status="completed",
    )
    existing_investigation = MagicMock(
        id=10,
        failure_id=1,
    )

    monkeypatch.setattr(
        failures_api,
        "get_job_by_idempotency_key",
        lambda db, key: existing_job,
    )

    mock_db.get.return_value = existing_investigation

    create_investigation_mock = MagicMock()
    create_job_mock = MagicMock()
    dispatch_mock = MagicMock()

    monkeypatch.setattr(
        failures_api,
        "create_investigation",
        create_investigation_mock,
    )
    monkeypatch.setattr(
        failures_api,
        "create_job",
        create_job_mock,
    )
    monkeypatch.setattr(
        failures_api.investigate_failure,
        "apply_async",
        dispatch_mock,
    )

    response = developer_client.post(
        "/api/v1/failures/1/investigate",
        headers={"Idempotency-Key": "duplicate-test-001"},
    )

    assert response.status_code == 202
    assert response.json() == {
        "failure_id": 1,
        "job_id": 20,
        "status": "completed",
    }

    create_investigation_mock.assert_not_called()
    create_job_mock.assert_not_called()
    dispatch_mock.assert_not_called()