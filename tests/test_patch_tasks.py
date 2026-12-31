
from unittest.mock import MagicMock

import pytest

from app import tasks


@pytest.fixture
def mock_task_db(monkeypatch):
    db = MagicMock()

    monkeypatch.setattr(
        tasks,
        "SessionLocal",
        lambda: db,
    )

    return db



def setup_task_data(db):
    job = MagicMock(
        id=30,
        investigation_id=10,
        status="pending",
        progress=0,
        message="Patch testing queued",
    )

    patch = MagicMock(
        id=1,
        investigation_id=10,
        diff="diff --git a/example.py b/example.py\n",
        diff_hash="",
        tests_after=None,
    )

    investigation = MagicMock(
        id=10,
        failure_id=20,
    )

    failure = MagicMock(
        id=20,
        status="investigating",
    )

    def get_side_effect(model, record_id):
        if model.__name__ == "Job":
            return job

        if model.__name__ == "Patch":
            return patch

        if model.__name__ == "Investigation":
            return investigation

        if model.__name__ == "Failure":
            return failure

        return None

    db.get.side_effect = get_side_effect

    # Keep existing return values unchanged.
    db.test_investigation = investigation
    db.test_failure = failure

    return job, patch


def test_patch_task_passed(mock_task_db, monkeypatch):
    job, patch = setup_task_data(mock_task_db)

    # Calculate correct diff hash.
    import hashlib

    patch.diff_hash = hashlib.sha256(
        patch.diff.encode("utf-8")
    ).hexdigest()

    result = MagicMock(
        passed=True,
        exit_code=0,
        stdout="10 passed",
        stderr="",
        duration_seconds=2.5,
    )

    test_patch_mock = MagicMock(
        return_value=(patch, result)
    )

    monkeypatch.setattr(
        tasks,
        "test_patch",
        test_patch_mock,
    )

    response = tasks.test_patch_task.run(30, 1)

    assert response["status"] == "passed"
    assert response["patch_id"] == 1

    assert patch.tests_after == {
        "status": "passed",
        "exit_code": 0,
        "stdout": "10 passed",
        "stderr": "",
        "duration_seconds": 2.5,
    }

    assert job.status == "completed"
    assert job.progress == 100

    assert mock_task_db.commit.call_count == 3
    assert mock_task_db.test_failure.status == "waiting_approval"


def test_patch_task_pytest_failed(mock_task_db, monkeypatch):
    job, patch = setup_task_data(mock_task_db)

    import hashlib

    patch.diff_hash = hashlib.sha256(
        patch.diff.encode("utf-8")
    ).hexdigest()

    result = MagicMock(
        passed=False,
        exit_code=1,
        stdout="2 failed, 8 passed",
        stderr="",
        duration_seconds=3.2,
    )

    monkeypatch.setattr(
        tasks,
        "test_patch",
        MagicMock(return_value=(patch, result)),
    )

    response = tasks.test_patch_task.run(30, 1)

    assert response["status"] == "failed"

    assert patch.tests_after["status"] == "failed"
    assert patch.tests_after["exit_code"] == 1

    # Sandbox execution completed even though pytest failed.
    assert job.status == "completed"
    assert job.progress == 100
    assert mock_task_db.test_failure.status == "investigating"


def test_patch_task_rejects_modified_diff(
    mock_task_db,
):
    job, patch = setup_task_data(mock_task_db)

    patch.diff_hash = "incorrect-hash"

    with pytest.raises(
        ValueError,
        match="Patch diff integrity check failed",
    ):
        tasks.test_patch_task.run(30, 1)

    assert job.status == "failed"
    assert job.message == "Patch testing failed"


def test_patch_task_handles_sandbox_exception(
    mock_task_db,
    monkeypatch,
):
    job, patch = setup_task_data(mock_task_db)

    import hashlib

    patch.diff_hash = hashlib.sha256(
        patch.diff.encode("utf-8")
    ).hexdigest()

    monkeypatch.setattr(
        tasks,
        "test_patch",
        MagicMock(side_effect=RuntimeError("Sandbox error")),
    )

    with pytest.raises(RuntimeError, match="Sandbox error"):
        tasks.test_patch_task.run(30, 1)

    assert job.status == "failed"
    assert job.message == "Patch testing failed"
