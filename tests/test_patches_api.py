
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.auth.dependencies import get_current_user
from app.database import get_db
from app.models import User
from app.api.v1 import patches as patches_api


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


@pytest.fixture
def reviewer_client(client, reviewer_user, mock_db):
    app.dependency_overrides[get_current_user] = lambda: reviewer_user
    app.dependency_overrides[get_db] = lambda: mock_db

    yield client

    app.dependency_overrides.clear()


@pytest.fixture
def valid_request():
    return {
        "base_commit_sha": "abcdef1234567",
    }


def setup_valid_patch(mock_db):
    patch = MagicMock(
        id=1,
        investigation_id=10,
        tests_after=None,
    )

    investigation = MagicMock(
        id=10,
        failure_id=20,
    )

    failure = MagicMock(
        id=20,
        commit_sha="abcdef1234567",
    )

    mock_db.get.side_effect = [
        patch,
        investigation,
        failure,
    ]

    return patch, investigation, failure


def test_patch_test_returns_202_and_dispatches_task(
    developer_client,
    mock_db,
    valid_request,
    monkeypatch,
):
    setup_valid_patch(mock_db)

    monkeypatch.setattr(
        patches_api,
        "get_job_by_idempotency_key",
        lambda db, key: None,
    )

    job = MagicMock(id=30)

    monkeypatch.setattr(
        patches_api,
        "create_job",
        lambda **kwargs: job,
    )

    dispatch_mock = MagicMock()

    monkeypatch.setattr(
        patches_api.test_patch_task,
        "apply_async",
        dispatch_mock,
    )

    response = developer_client.post(
        "/api/v1/patches/1/test",
        json=valid_request,
        headers={"Idempotency-Key": "patch-test-001"},
    )

    assert response.status_code == 202
    assert response.json()["patch_id"] == "1"
    assert response.json()["status"] == "queued"
    assert response.json()["job_id"] == "30"

    mock_db.commit.assert_called_once()
    dispatch_mock.assert_called_once()


def test_patch_test_returns_404_for_missing_patch(
    developer_client,
    mock_db,
    valid_request,
):
    mock_db.get.return_value = None

    response = developer_client.post(
        "/api/v1/patches/999/test",
        json=valid_request,
        headers={"Idempotency-Key": "patch-missing-001"},
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Patch not found."


def test_patch_test_returns_409_for_wrong_base_commit(
    developer_client,
    mock_db,
    valid_request,
):
    patch = MagicMock(
        id=1,
        investigation_id=10,
    )

    investigation = MagicMock(
        id=10,
        failure_id=20,
    )

    failure = MagicMock(
        id=20,
        commit_sha="1111111234567",
    )

    mock_db.get.side_effect = [
        patch,
        investigation,
        failure,
    ]

    response = developer_client.post(
        "/api/v1/patches/1/test",
        json=valid_request,
        headers={"Idempotency-Key": "patch-commit-001"},
    )

    assert response.status_code == 409
    assert "Base commit" in response.json()["detail"]


def test_patch_test_returns_422_without_idempotency_key(
    developer_client,
    valid_request,
):
    response = developer_client.post(
        "/api/v1/patches/1/test",
        json=valid_request,
    )

    assert response.status_code == 422


def test_patch_test_returns_422_for_invalid_request(
    developer_client,
):
    response = developer_client.post(
        "/api/v1/patches/1/test",
        json={"base_commit_sha": "invalid"},
        headers={"Idempotency-Key": "patch-invalid-001"},
    )

    assert response.status_code == 422


def test_reviewer_cannot_start_patch_test(
    reviewer_client,
    valid_request,
):
    response = reviewer_client.post(
        "/api/v1/patches/1/test",
        json=valid_request,
        headers={"Idempotency-Key": "patch-reviewer-001"},
    )

    assert response.status_code == 403


def test_unauthenticated_user_cannot_start_patch_test(client, valid_request):
    response = client.post(
        "/api/v1/patches/1/test",
        json=valid_request,
        headers={"Idempotency-Key": "patch-unauthorized-001"},
    )

    assert response.status_code == 401


def test_duplicate_idempotency_key_returns_existing_job(
    developer_client,
    mock_db,
    valid_request,
    monkeypatch,
):
    patch = MagicMock(
        id=1,
        investigation_id=10,
        tests_after=None,
    )

    investigation = MagicMock(id=10, failure_id=20)
    failure = MagicMock(id=20, commit_sha="abcdef1234567")

    existing_job = MagicMock(
        id=30,
        investigation_id=10,
        status="pending",
        message="Patch testing queued",
    )

    mock_db.get.side_effect = [
        patch,
        investigation,
        failure,
        investigation,
    ]

    monkeypatch.setattr(
        patches_api,
        "get_job_by_idempotency_key",
        lambda db, key: existing_job,
    )

    create_job_mock = MagicMock()
    dispatch_mock = MagicMock()

    monkeypatch.setattr(
        patches_api,
        "create_job",
        create_job_mock,
    )

    monkeypatch.setattr(
        patches_api.test_patch_task,
        "apply_async",
        dispatch_mock,
    )

    response = developer_client.post(
        "/api/v1/patches/1/test",
        json=valid_request,
        headers={"Idempotency-Key": "patch-duplicate-001"},
    )

    assert response.status_code == 202
    assert response.json()["status"] == "queued"
    assert response.json()["job_id"] == "30"

    create_job_mock.assert_not_called()
    dispatch_mock.assert_not_called()


def test_duplicate_key_for_another_patch_returns_409(
    developer_client,
    mock_db,
    valid_request,
    monkeypatch,
):
    patch = MagicMock(id=1, investigation_id=10)
    investigation = MagicMock(id=10, failure_id=20)
    failure = MagicMock(id=20, commit_sha="abcdef1234567")

    existing_job = MagicMock(
        id=30,
        investigation_id=99,
        status="pending",
    )

    mock_db.get.side_effect = [
        patch,
        investigation,
        failure,
        None,
    ]

    monkeypatch.setattr(
        patches_api,
        "get_job_by_idempotency_key",
        lambda db, key: existing_job,
    )

    response = developer_client.post(
        "/api/v1/patches/1/test",
        json=valid_request,
        headers={"Idempotency-Key": "patch-conflict-001"},
    )

    assert response.status_code == 409


def test_completed_job_returns_actual_test_result(
    developer_client,
    mock_db,
    valid_request,
    monkeypatch,
):
    patch = MagicMock(
        id=1,
        investigation_id=10,
        tests_after={"status": "passed"},
    )

    investigation = MagicMock(id=10, failure_id=20)
    failure = MagicMock(id=20, commit_sha="abcdef1234567")

    existing_job = MagicMock(
        id=30,
        investigation_id=10,
        status="completed",
        message="Patch tests passed",
    )

    mock_db.get.side_effect = [
        patch,
        investigation,
        failure,
        investigation,
    ]

    monkeypatch.setattr(
        patches_api,
        "get_job_by_idempotency_key",
        lambda db, key: existing_job,
    )

    response = developer_client.post(
        "/api/v1/patches/1/test",
        json=valid_request,
        headers={"Idempotency-Key": "patch-completed-001"},
    )

    assert response.status_code == 202
    assert response.json()["status"] == "passed"
