from unittest.mock import MagicMock

import pytest

from app import tasks


@pytest.fixture
def mock_investigation_db(monkeypatch):
    db = MagicMock()

    job = MagicMock(
        id=30,
        investigation_id=10,
        status="pending",
        progress=0,
        message="Investigation queued",
    )

    investigation = MagicMock(
        id=10,
        failure_id=20,
        status="pending",
        attempts=0,
        category="dependency",
        evidence={},
    )

    failure = MagicMock(
        id=20,
        status="new",
    )

    def get_side_effect(model, record_id):
        if model.__name__ == "Job":
            return job

        if model.__name__ == "Investigation":
            return investigation

        if model.__name__ == "Failure":
            return failure

        return None

    db.get.side_effect = get_side_effect

    monkeypatch.setattr(
        tasks,
        "SessionLocal",
        lambda: db,
    )

    return db, job, investigation, failure


def test_investigate_failure_success(mock_investigation_db):
    db, job, investigation, failure = mock_investigation_db

    response = tasks.investigate_failure.run(30)

    assert response["status"] == "completed"
    assert response["job_id"] == 30
    assert response["investigation_id"] == 10

    assert failure.status == "investigating"
    assert investigation.status == "completed"
    assert investigation.attempts == 1

    assert job.status == "completed"
    assert job.progress == 100

    assert investigation.evidence["classification"] == "dependency"
    assert investigation.evidence["analysis_type"] == "rule_based"

    assert db.commit.call_count == 2


def test_investigate_failure_retry_allowed(mock_investigation_db):
    db, job, investigation, failure = mock_investigation_db

    failure.status = "investigating"

    response = tasks.investigate_failure.run(30)

    assert response["status"] == "completed"
    assert failure.status == "investigating"
    assert investigation.attempts == 1


def test_investigate_failure_rejects_invalid_status(mock_investigation_db):
    db, job, investigation, failure = mock_investigation_db

    failure.status = "rejected"

    with pytest.raises(ValueError, match="Cannot investigate failure"):
        tasks.investigate_failure.run(30)

    assert db.rollback.called
    assert failure.status == "rejected"