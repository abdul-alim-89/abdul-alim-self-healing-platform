import re

from core.models import Failure


CLASSIFICATION_RULES = [
    (
        "validation",
        [
            r"\bValueError\b",
            r"\bTypeError\b",
            r"\bAssertionError\b",
            r"invalid",
            r"validation",
            r"required field",
            r"must be greater",
        ],
    ),
    (
        "database",
        [
            r"\bIntegrityError\b",
            r"\bOperationalError\b",
            r"\bDatabaseError\b",
            r"database",
            r"sql",
            r"constraint",
            r"duplicate key",
        ],
    ),
    (
        "network",
        [
            r"\bConnectionError\b",
            r"\bTimeoutError\b",
            r"\bConnectionTimeout\b",
            r"connection refused",
            r"connection reset",
            r"timed out",
            r"network",
        ],
    ),
    (
        "permission",
        [
            r"\bPermissionError\b",
            r"\bPermissionDenied\b",
            r"\bAccessDenied\b",
            r"permission denied",
            r"access denied",
            r"unauthorized",
            r"forbidden",
        ],
    ),
]


def classify_failure(failure: Failure) -> str:
    """Classify a failure using deterministic rules."""

    text = f"{failure.error_type} {failure.message}".lower()

    for category, patterns in CLASSIFICATION_RULES:
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return category

    return "unknown"