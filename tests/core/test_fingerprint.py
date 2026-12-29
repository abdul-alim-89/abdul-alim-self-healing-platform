from core.fingerprint import generate_fingerprint
from core.models import Failure
from core.fingerprint import generate_fingerprint, normalize_message

def make_failure(message):
    return Failure(
        error_type="ValueError",
        message=message,
        file_path="/project/app/orders.py",
        line_number=45,
        function_name="create_order",
        test_name="test_create_order",
    )


def test_same_error_generates_same_fingerprint():
    first = make_failure("Order 123 failed at 10:30")
    second = make_failure("Order 456 failed at 11:45")

    assert generate_fingerprint(first) == generate_fingerprint(second)


def test_different_error_generates_different_fingerprint():
    first = make_failure("Invalid order")
    second = make_failure("Database connection failed")

    assert generate_fingerprint(first) != generate_fingerprint(second)


def test_line_number_does_not_change_fingerprint():
    first = make_failure("Invalid order")
    second = make_failure("Invalid order")

    second.line_number = 99

    assert generate_fingerprint(first) == generate_fingerprint(second)


def test_different_function_generates_different_fingerprint():
    first = make_failure("Invalid order")
    second = make_failure("Invalid order")

    second.function_name = "update_order"

    assert generate_fingerprint(first) != generate_fingerprint(second)


def test_fingerprint_is_sha256():
    failure = make_failure("Invalid order")

    fingerprint = generate_fingerprint(failure)

    assert len(fingerprint) == 64
    assert all(c in "0123456789abcdef" for c in fingerprint)

def test_uuid_does_not_change_fingerprint():
    first = make_failure(
        "Request failed: 123e4567-e89b-12d3-a456-426614174000"
    )
    second = make_failure(
        "Request failed: 987e6543-e21b-12d3-a456-426614174999"
    )

    assert generate_fingerprint(first) == generate_fingerprint(second)


def test_memory_address_does_not_change_fingerprint():
    first = make_failure("Object error at 0x7f123abc")
    second = make_failure("Object error at 0x7f987def")

    assert generate_fingerprint(first) == generate_fingerprint(second)


def test_timestamp_does_not_change_fingerprint():
    first = make_failure("Failure at 2026-12-28T10:30:45Z")
    second = make_failure("Failure at 2026-12-29T11:45:30Z")

    assert generate_fingerprint(first) == generate_fingerprint(second)


def test_temporary_path_does_not_change_fingerprint():
    first = make_failure("Cannot read /tmp/run-123/file.txt")
    second = make_failure("Cannot read /tmp/run-456/file.txt")

    assert generate_fingerprint(first) == generate_fingerprint(second)