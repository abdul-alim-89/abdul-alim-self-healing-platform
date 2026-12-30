import json
from uuid import UUID

from fastapi.testclient import TestClient

from app.main import app


def test_request_id_header_exists():
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    request_id = response.headers["X-Request-ID"]

    # Verify that request ID is a valid UUID.
    UUID(request_id)


def test_each_request_gets_unique_request_id():
    client = TestClient(app)

    first_response = client.get("/health")
    second_response = client.get("/health")

    first_id = first_response.headers["X-Request-ID"]
    second_id = second_response.headers["X-Request-ID"]

    assert first_id != second_id


def test_request_logs_contain_structured_fields(caplog):
    caplog.set_level("INFO")

    client = TestClient(app)
    response = client.get("/health")

    request_id = response.headers["X-Request-ID"]

    matching_logs = [
        record
        for record in caplog.records
        if record.name == "self_healing.api"
        and "request_completed" in record.getMessage()
    ]

    assert matching_logs

    log_data = json.loads(matching_logs[-1].getMessage())

    assert log_data["request_id"] == request_id
    assert log_data["method"] == "GET"
    assert log_data["path"] == "/health"
    assert log_data["status_code"] == 200
    assert isinstance(log_data["duration_ms"], (int, float))