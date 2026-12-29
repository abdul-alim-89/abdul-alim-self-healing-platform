
import os
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

from core.exceptions import PatchRejected, SandboxError
from core.models import Patch, TestResult
from core.patch_checker import validate_patch


def _stop_process(process: subprocess.Popen) -> None:
    """Stop the process and its child processes."""
    if process.poll() is not None:
        return

    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass

    process.wait()


def _verify_base_commit(root: Path, patch: Patch) -> None:
    """Ensure the patch was generated against the current HEAD."""

    if not patch.base_commit:
        raise PatchRejected("Patch base commit is required.")

    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
    except subprocess.TimeoutExpired as exc:
        raise SandboxError(
            "Base commit verification timed out."
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise SandboxError(
            "Could not determine the project's current Git commit."
        ) from exc
    except OSError as exc:
        raise SandboxError(
            f"Git verification failed: {exc}"
        ) from exc

    current_commit = result.stdout.strip()

    if patch.base_commit.strip() != current_commit:
        raise PatchRejected(
            "Patch base commit does not match the current project HEAD."
        )


def run_patch_in_sandbox(
    project_root: str,
    patch: Patch,
    timeout_seconds: int = 30,
) -> TestResult:
    """
    Apply a patch to a temporary project copy and run pytest there.

    The original project is never modified by this function.
    """

    validate_patch(patch)

    root = Path(project_root).resolve()

    if not root.is_dir():
        raise SandboxError(
            f"Project directory does not exist: {root}"
        )

    if timeout_seconds <= 0:
        raise ValueError(
            "timeout_seconds must be greater than zero."
        )

    if not (root / ".git").exists():
        raise SandboxError(
            "Project must be a Git repository."
        )

    # Verify patch freshness before creating the sandbox.
    _verify_base_commit(root, patch)

    ignored = shutil.ignore_patterns(
        ".git",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
    )

    with tempfile.TemporaryDirectory(
        prefix="self-healing-"
    ) as temp_dir:

        sandbox = Path(temp_dir) / "project"

        try:
            shutil.copytree(
                root,
                sandbox,
                ignore=ignored,
            )

            check_result = subprocess.run(
                ["git", "apply", "--check", "-"],
                input=patch.diff,
                text=True,
                capture_output=True,
                cwd=sandbox,
                timeout=10,
                check=False,
            )

            if check_result.returncode != 0:
                raise PatchRejected(
                    "Patch cannot be applied: "
                    + check_result.stderr.strip()
                )

            apply_result = subprocess.run(
                ["git", "apply", "-"],
                input=patch.diff,
                text=True,
                capture_output=True,
                cwd=sandbox,
                timeout=10,
                check=False,
            )

            if apply_result.returncode != 0:
                raise PatchRejected(
                    "Patch application failed: "
                    + apply_result.stderr.strip()
                )

            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-q",
                ],
                cwd=sandbox,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )

            try:
                stdout, stderr = process.communicate(
                    timeout=timeout_seconds
                )

                return TestResult(
                    passed=process.returncode == 0,
                    exit_code=process.returncode,
                    stdout=stdout,
                    stderr=stderr,
                )

            except subprocess.TimeoutExpired:
                _stop_process(process)

                return TestResult(
                    passed=False,
                    exit_code=-1,
                    stdout="",
                    stderr=(
                        f"Tests exceeded the {timeout_seconds}-second "
                        "timeout and were terminated."
                    ),
                    duration_seconds=float(timeout_seconds),
                )

        except subprocess.TimeoutExpired as exc:
            raise SandboxError(
                "Patch operation exceeded its time limit."
            ) from exc

        except OSError as exc:
            raise SandboxError(
                f"Sandbox operation failed: {exc}"
            ) from exc
