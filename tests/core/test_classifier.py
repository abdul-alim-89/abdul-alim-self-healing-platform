import pytest

from core.classifier import classify_failure
from core.models import Failure


def make_failure(error_type, message):
    return Failure(
        error_type=error_type,
        message=message,
        file_path="app/orders.py",
        line_number=10,
        function_name="create_order",
        test_name="test_create_order",
    )


@pytest.mark.parametrize(
    "error_type,message,expected",
    [
        ("ValueError", "Invalid quantity", "validation"),
        ("TypeError", "Invalid input type", "validation"),
        ("AssertionError", "Expected 100 but got 90", "validation"),
        ("IntegrityError", "Duplicate key violation", "database"),
        ("OperationalError", "Database unavailable", "database"),
        ("ConnectionError", "Connection refused", "network"),
        ("TimeoutError", "Request timed out", "network"),
        ("PermissionError", "Access denied", "permission"),
        ("RuntimeError", "Something unexpected happened", "unknown"),
    ],
)
def test_classifies_failure(error_type, message, expected):
    failure = make_failure(error_type, message)

    assert classify_failure(failure) == expected


def test_classifier_is_case_insensitive():
    failure = make_failure("RuntimeError", "DATABASE CONNECTION FAILED")

    assert classify_failure(failure) == "database"