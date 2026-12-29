import hashlib
import json
import re

from core.models import Failure


def normalize_message(message: str) -> str:
    """Remove dynamic values that should not affect the fingerprint."""

    value = message.strip()

    # UUIDs
    value = re.sub(
        r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-"
        r"[0-9a-fA-F]{12}\b",
        "<UUID>",
        value,
    )

    # Memory addresses: 0x7f123abc
    value = re.sub(r"\b0x[0-9a-fA-F]+\b", "<MEMORY_ADDRESS>", value)

    # Timestamps
    value = re.sub(
        r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}"
        r"(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?\b",
        "<TIMESTAMP>",
        value,
    )

    # Time values: 10:30:45
    value = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", "<TIME>", value)

    # Temporary paths
    value = re.sub(
        r"(?<!\w)(?:/tmp|/var/folders|/private/var/folders)/\S+",
        "<TEMP_PATH>",
        value,
    )

    # Dynamic IDs: user_id=123, order-id: 456
    value = re.sub(
        r"\b((?:user|order|request|customer|account|session)[_-]?id)"
        r"\s*[:=]\s*[\w-]+",
        r"\1=<ID>",
        value,
        flags=re.IGNORECASE,
    )

    # Common entity references: Order 123, User #456
    value = re.sub(
        r"\b(order|user|customer|account)\s+#?\d+\b",
        r"\1 <ID>",
        value,
        flags=re.IGNORECASE,
    )

    # Normalize whitespace
    value = re.sub(r"\s+", " ", value)

    return value.lower()


def generate_fingerprint(failure: Failure) -> str:
    """Generate a stable SHA-256 fingerprint for a failure."""

    signature = {
        "error_type": failure.error_type,
        "message": normalize_message(failure.message),
        "file_path": failure.file_path,
        "function_name": failure.function_name,
        "test_name": failure.test_name,
    }

    canonical_signature = json.dumps(
        signature,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        canonical_signature.encode("utf-8")
    ).hexdigest()