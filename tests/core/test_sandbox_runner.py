
import subprocess

import pytest

from core.exceptions import PatchRejected
from core.models import Patch
from core.sandbox_runner import run_patch_in_sandbox


def create_git_project(tmp_path, replacement_code):
    project = tmp_path / "sample_project"
    project.mkdir()

    (project / "app.py").write_text(
        "def get_value():\n"
        "    return 1\n",
        encoding="utf-8",
    )

    (project / "test_app.py").write_text(
        "from app import get_value\n\n"
        "def test_get_value():\n"
        "    assert get_value() == 2\n",
        encoding="utf-8",
    )

    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=project,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"],
        cwd=project,
        check=True,
    )
    subprocess.run(
        ["git", "add", "app.py", "test_app.py"],
        cwd=project,
        check=True,
    )
    subprocess.run(
        ["git", "commit", "-m", "initial"],
        cwd=project,
        check=True,
        capture_output=True,
    )

    base_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    # Generate a real unified Git diff.
    (project / "app.py").write_text(
        replacement_code,
        encoding="utf-8",
    )

    diff = subprocess.run(
        ["git", "diff", "--", "app.py"],
        cwd=project,
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    # Restore original project file.
    subprocess.run(
        ["git", "checkout", "--", "app.py"],
        cwd=project,
        check=True,
    )

    return project, diff, base_commit


def test_patch_passes_in_sandbox_without_changing_original(tmp_path):
    project, diff, base_commit = create_git_project(
        tmp_path,
        "def get_value():\n"
        "    return 2\n",
    )

    patch = Patch(
        files=["app.py"],
        changed_lines=2,
        diff=diff,
        base_commit=base_commit,
    )

    result = run_patch_in_sandbox(
        project_root=str(project),
        patch=patch,
        timeout_seconds=10,
    )

    assert result.passed is True
    assert result.exit_code == 0
    assert (project / "app.py").read_text() == (
        "def get_value():\n"
        "    return 1\n"
    )


def test_patch_failing_tests_returns_failed_result(tmp_path):
    project, diff, base_commit = create_git_project(
        tmp_path,
        "def get_value():\n"
        "    return 3\n",
    )

    patch = Patch(
        files=["app.py"],
        changed_lines=2,
        diff=diff,
        base_commit=base_commit,
    )

    result = run_patch_in_sandbox(
        project_root=str(project),
        patch=patch,
        timeout_seconds=10,
    )

    assert result.passed is False
    assert result.exit_code != 0


def test_sandbox_timeout_terminates_tests(tmp_path):
    project, diff, base_commit = create_git_project(
        tmp_path,
        "import time\n\n"
        "def get_value():\n"
        "    time.sleep(5)\n"
        "    return 2\n",
    )

    patch = Patch(
        files=["app.py"],
        changed_lines=5,
        diff=diff,
        base_commit=base_commit,
    )

    result = run_patch_in_sandbox(
        project_root=str(project),
        patch=patch,
        timeout_seconds=1,
    )

    assert result.passed is False
    assert result.exit_code == -1
    assert "timeout" in result.stderr.lower()


def test_stale_patch_is_rejected(tmp_path):
    project, diff, base_commit = create_git_project(
        tmp_path,
        "def get_value():\n"
        "    return 2\n",
    )

    # Simulate a newer commit after the patch was generated.
    subprocess.run(
        ["git", "commit", "--allow-empty", "-m", "newer commit"],
        cwd=project,
        check=True,
        capture_output=True,
    )

    patch = Patch(
        files=["app.py"],
        changed_lines=2,
        diff=diff,
        base_commit=base_commit,
    )

    with pytest.raises(PatchRejected, match="base commit"):
        run_patch_in_sandbox(
            project_root=str(project),
            patch=patch,
            timeout_seconds=10,
        )
