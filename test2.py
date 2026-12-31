import subprocess
import difflib
from pathlib import Path

from core.models import Patch
from core.sandbox_runner import run_patch_in_sandbox

root = Path.cwd()
source = root / "demo_app/shoplite.py"

original = source.read_text(encoding="utf-8")

old_code = '''        customer_name = str(payload.get("customer_name", "")).strip()
        raw_items = payload.get("items")
        if not customer_name:
            raise ValueError("customer_name is required")
'''

new_code = '''        raw_customer_name = payload.get("customer_name")
        if not isinstance(raw_customer_name, str) or not raw_customer_name.strip():
            raise ValueError("customer_name is required")
        customer_name = raw_customer_name.strip()
        raw_items = payload.get("items")
'''

if old_code not in original:
    raise RuntimeError("Expected source code was not found.")

updated = original.replace(old_code, new_code, 1)

diff = "".join(difflib.unified_diff(
    original.splitlines(keepends=True),
    updated.splitlines(keepends=True),
    fromfile="a/demo_app/shoplite.py",
    tofile="b/demo_app/shoplite.py",
))

changed_lines = sum(
    1 for line in diff.splitlines()
    if (line.startswith("+") and not line.startswith("+++"))
    or (line.startswith("-") and not line.startswith("---"))
)

base_commit = subprocess.run(
    ["git", "rev-parse", "HEAD"],
    cwd=root,
    capture_output=True,
    text=True,
    check=True,
).stdout.strip()

patch = Patch(
    files=["demo_app/shoplite.py"],
    changed_lines=changed_lines,
    diff=diff,
    base_commit=base_commit,
)

print("Changed lines:", changed_lines)
print("Base commit:", base_commit)
print("Running patch in sandbox...")

result = run_patch_in_sandbox(
    project_root=str(root),
    patch=patch,
    timeout_seconds=30,
)

print("\nPassed:", result.passed)
print("Exit code:", result.exit_code)
print("Output:")
print(result.stdout)
print(result.stderr)

assert source.read_text(encoding="utf-8") == original, (
    "Original project file was modified!"
)

print("\nOriginal project file unchanged.")