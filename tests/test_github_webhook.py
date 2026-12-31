import hashlib
import hmac
import json

from fastapi.testclient import TestClient

from app.main import app
from app.auth.github_webhook import GITHUB_WEBHOOK_SECRET


client = TestClient(app)


def create_signature(payload: bytes) -> str:
    digest = hmac.new(
        GITHUB_WEBHOOK_SECRET.encode("utf-8"),
        payload,
        hashlib.sha256,
    ).hexdigest()

    return f"sha256={digest}"


def test_github_webhook_accepts_valid_signature():
    payload = json.dumps({"action": "completed"}).encode("utf-8")

    response = client.post(
        "/api/v1/webhooks/github",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": create_signature(payload),
            "X-GitHub-Event": "workflow_run",
            "X-GitHub-Delivery": "delivery-123",
        },
    )

    assert response.status_code == 202
    assert response.json()["status"] == "accepted"


def test_github_webhook_rejects_missing_signature():
    response = client.post(
        "/api/v1/webhooks/github",
        json={"action": "completed"},
        headers={
            "X-GitHub-Event": "workflow_run",
            "X-GitHub-Delivery": "delivery-123",
        },
    )

    assert response.status_code == 401


def test_github_webhook_rejects_invalid_signature():
    response = client.post(
        "/api/v1/webhooks/github",
        json={"action": "completed"},
        headers={
            "X-Hub-Signature-256": "sha256=invalid",
            "X-GitHub-Event": "workflow_run",
            "X-GitHub-Delivery": "delivery-123",
        },
    )

    assert response.status_code == 401

def test_github_webhook_rejects_invalid_json():
    payload = b"invalid-json"

    response = client.post(
        "/api/v1/webhooks/github",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "X-Hub-Signature-256": create_signature(payload),
            "X-GitHub-Event": "workflow_run",
            "X-GitHub-Delivery": "delivery-456",
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid JSON payload."