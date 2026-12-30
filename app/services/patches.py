
from pathlib import Path

from sqlalchemy.orm import Session

from app.models import Patch as PatchModel
from app.models import Investigation, Failure
from core.models import Patch as CorePatch
from core.models import TestResult
from core.sandbox_runner import run_patch_in_sandbox
from core.patch_checker import _get_diff_stats


def test_patch(
    db: Session,
    patch_id: int,
    project_root: str,
    timeout_seconds: int = 30,
) -> tuple[PatchModel | None, TestResult | None]:
    patch_record = db.get(PatchModel, patch_id)

    if patch_record is None:
        return None, None

    investigation = db.get(
        Investigation,
        patch_record.investigation_id,
    )

    if investigation is None:
        return patch_record, None

    failure = db.get(Failure, investigation.failure_id)

    if failure is None:
        return patch_record, None

    files, changed_lines = _get_diff_stats(patch_record.diff)

    core_patch = CorePatch(
        files=sorted(files),
        changed_lines=changed_lines,
        diff=patch_record.diff,
        base_commit=failure.commit_sha,
    )

    result = run_patch_in_sandbox(
        project_root=str(Path(project_root).resolve()),
        patch=core_patch,
        timeout_seconds=timeout_seconds,
    )

    return patch_record, result
