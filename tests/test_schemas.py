import pytest
from pydantic import ValidationError

from app.schemas import (
    APIResponse,
    FailureCreateRequest,
    LoginRequest,
    PaginationParams,
    PatchDecisionRequest,
    UserResponse,
)


def test_failure_request_accepts_valid_data():
    payload = FailureCreateRequest(
        repo="owner/repo",
        commit_sha="a1b2c3d4e5f6789",
        test_name="test_invoice",
        log="AssertionError: expected 500",
    )

    assert payload.repo == "owner/repo"


@pytest.mark.parametrize(
    "commit_sha",
    ["123", "invalid-sha", "a" * 41],
)
def test_failure_request_rejects_invalid_commit_sha(commit_sha):
    with pytest.raises(ValidationError):
        FailureCreateRequest(
            repo="owner/repo",
            commit_sha=commit_sha,
            test_name="test_invoice",
            log="Test failed",
        )


def test_login_rejects_short_password():
    with pytest.raises(ValidationError):
        LoginRequest(username="developer", password="short")


def test_user_rejects_invalid_role():
    with pytest.raises(ValidationError):
        UserResponse(
            id="user-1",
            username="developer",
            role="superuser",
        )


def test_pagination_rejects_invalid_values():
    with pytest.raises(ValidationError):
        PaginationParams(page=0, limit=20)

    with pytest.raises(ValidationError):
        PaginationParams(page=1, limit=101)


def test_patch_decision_rejects_invalid_decision():
    with pytest.raises(ValidationError):
        PatchDecisionRequest(decision="maybe")


def test_api_response_uses_independent_default_data():
    first = APIResponse(success=True, message="OK")
    second = APIResponse(success=True, message="OK")

    first.data["failure_id"] = "failure-1"

    assert second.data == {}
