
import subprocess

import pytest

from core.exceptions import PatchRejected
from core.models import Patch
from core.patch_checker import validate_patch


def make_patch(tmp_path, files, replacement_lines):
    project = tmp_path / "project"
    project.mkdir()

    for index, file_path in enumerate(files):
        target = project / file_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            f"def example_{index}():\n"
            "    return 1\n",
            encoding="utf-8",
        )

    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=project, check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=project, check=True,
    )
    subprocess.run(["git", "add", "."], cwd=project, check=True)
    subprocess.run(
        ["git", "commit", "-m", "initial"],
        cwd=project, check=True, capture_output=True,
    )

    for file_path in files:
        target = project / file_path
        target.write_text(
            replacement_lines,
            encoding="utf-8",
        )

    diff = subprocess.run(
        ["git", "diff"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    # Count actual added and deleted lines.
    stats = subprocess.run(
        ["git", "apply", "--numstat", "-z", "-"],
        cwd=project,
        input=diff,
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    changed_lines = sum(
        int(field)
        for entry in stats.rstrip("\0").split("\0")
        for field in entry.split("\t", 2)[:2]
    )

    return Patch(
        files=files,
        changed_lines=changed_lines,
        diff=diff,
    )


def test_accepts_valid_patch(tmp_path):
    patch = make_patch(
        tmp_path, ["app/orders.py"], "def example():\n    return 2\n"
    )

    assert validate_patch(patch) is True


def test_accepts_two_files(tmp_path):
    patch = make_patch(
        tmp_path,
        ["app/orders.py", "app/invoices.py"],
        "def example():\n    return 2\n",
    )

    assert validate_patch(patch) is True


@pytest.mark.parametrize(
    "path",
    [
        "tests/test_orders.py",
        ".github/workflows/ci.yml",
        "app/auth.py",
        ".env",
    ],
)
def test_rejects_protected_paths(tmp_path, path):
    patch = make_patch(tmp_path, [path], "new content\n")

    with pytest.raises(PatchRejected):
        validate_patch(patch)


def test_rejects_more_than_two_files(tmp_path):
    patch = make_patch(
        tmp_path,
        ["app/a.py", "app/b.py", "app/c.py"],
        "new content\n",
    )

    with pytest.raises(PatchRejected, match="too many files"):
        validate_patch(patch)



def test_rejects_more_than_40_changed_lines(tmp_path):
    patch = make_patch(
        tmp_path,
        ["app/orders.py"],
        "".join(f"line_{i}\n" for i in range(45)),
    )

    with pytest.raises(PatchRejected, match="too many"):
        validate_patch(patch)



@pytest.mark.parametrize(
    "path",
    [
        "../outside.py",
        "app/../../outside.py",
        "/etc/passwd",
        r"C:\Windows\system.ini",
    ],
)
def test_rejects_unsafe_paths(path):
    patch = Patch(
        files=[path],
        changed_lines=1,
        diff="sample diff",
    )

    with pytest.raises(PatchRejected):
        validate_patch(patch)


def test_rejects_empty_file_list():
    patch = Patch(files=[], changed_lines=0, diff="sample diff")

    with pytest.raises(PatchRejected):
        validate_patch(patch)


def test_rejects_negative_changed_lines():
    patch = Patch(
        files=["app/orders.py"],
        changed_lines=-1,
        diff="sample diff",
    )

    with pytest.raises(PatchRejected):
        validate_patch(patch)


def test_rejects_mismatched_file_metadata(tmp_path):
    patch = make_patch(
        tmp_path, ["app/orders.py"], "def example():\n    return 2\n"
    )
    patch.files = ["app/invoices.py"]

    with pytest.raises(PatchRejected, match="metadata"):
        validate_patch(patch)


def test_rejects_incorrect_changed_line_count(tmp_path):
    patch = make_patch(
        tmp_path, ["app/orders.py"], "def example():\n    return 2\n"
    )
    patch.changed_lines += 1

    with pytest.raises(PatchRejected, match="changed_lines metadata"):
        validate_patch(patch)
