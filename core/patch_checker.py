
import re
import subprocess
from pathlib import PurePosixPath, PureWindowsPath

from core.exceptions import PatchRejected
from core.models import Patch


PROTECTED_PATHS = (
    "tests",
    ".github",
    "app/auth.py",
    ".env",
)

MAX_FILES = 2
MAX_CHANGED_LINES = 40


def _normalize_path(raw_path: str) -> str:
    if not isinstance(raw_path, str) or not raw_path.strip():
        raise PatchRejected("Patch contains an invalid file path.")

    path = raw_path.strip().replace("\\", "/")

    if path.startswith("/") or PureWindowsPath(raw_path).is_absolute():
        raise PatchRejected(f"Absolute paths are not allowed: {raw_path}")

    if re.match(r"^[a-zA-Z]:", path):
        raise PatchRejected(f"Drive paths are not allowed: {raw_path}")

    parts = PurePosixPath(path).parts

    if ".." in parts:
        raise PatchRejected(f"Path traversal is not allowed: {raw_path}")

    normalized = str(PurePosixPath(path))

    if normalized in ("", "."):
        raise PatchRejected("Invalid patch file path.")

    for protected in PROTECTED_PATHS:
        if (
            normalized == protected
            or normalized.startswith(protected + "/")
        ):
            raise PatchRejected(
                f"Modifying protected path is not allowed: {raw_path}"
            )

    return normalized


def _get_diff_stats(diff: str) -> tuple[set[str], int]:
    """
    Parse a Git unified diff using Git itself.

    Returns:
        (modified file paths, total added and deleted lines)
    """
    if not isinstance(diff, str) or not diff.strip():
        raise PatchRejected("Patch diff cannot be empty.")

    try:
        result = subprocess.run(
            ["git", "apply", "--numstat", "-z", "-"],
            input=diff,
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise PatchRejected("Patch diff validation timed out.") from exc
    except OSError as exc:
        raise PatchRejected(
            f"Could not validate patch diff: {exc}"
        ) from exc

    if result.returncode != 0:
        raise PatchRejected(
            "Invalid Git diff: " + result.stderr.strip()
        )

    files = set()
    changed_lines = 0

    entries = result.stdout.split("\0")

    if entries and entries[-1] == "":
        entries.pop()

    index = 0

    while index < len(entries):
        fields = entries[index].split("\t", 2)

        if len(fields) != 3:
            raise PatchRejected("Invalid Git diff statistics.")

        added, deleted, path = fields

        if added == "-" or deleted == "-":
            raise PatchRejected("Binary patches are not allowed.")

        if not path:
            raise PatchRejected("Diff contains an invalid file path.")

        normalized_path = _normalize_path(path)
        files.add(normalized_path)

        changed_lines += int(added) + int(deleted)

        index += 1

    if not files:
        raise PatchRejected("Patch must modify at least one file.")

    return files, changed_lines


def validate_patch(patch: Patch) -> bool:
    """Validate patch metadata and its actual Git diff."""

    if not patch.files:
        raise PatchRejected("Patch must modify at least one file.")

    if len(patch.files) > MAX_FILES:
        raise PatchRejected(
            f"Patch modifies too many files. Maximum allowed: {MAX_FILES}."
        )

    if patch.changed_lines < 0:
        raise PatchRejected("Changed line count cannot be negative.")

    if patch.changed_lines > MAX_CHANGED_LINES:
        raise PatchRejected(
            f"Patch changes too many lines. Maximum allowed: {MAX_CHANGED_LINES}."
        )

    declared_files = {
        _normalize_path(path)
        for path in patch.files
    }

    actual_files, actual_changed_lines = _get_diff_stats(patch.diff)

    if declared_files != actual_files:
        raise PatchRejected(
            "Patch file metadata does not match actual diff paths."
        )

    if len(actual_files) > MAX_FILES:
        raise PatchRejected(
            f"Patch modifies too many files. Maximum allowed: {MAX_FILES}."
        )

    if actual_changed_lines > MAX_CHANGED_LINES:
        raise PatchRejected(
            f"Patch changes too many actual lines. Maximum allowed: {MAX_CHANGED_LINES}."
        )

    if patch.changed_lines != actual_changed_lines:
        raise PatchRejected(
            "Patch changed_lines metadata does not match actual diff."
        )

    return True
