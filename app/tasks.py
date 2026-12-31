
import hashlib
from pathlib import Path

from app.celery_app import celery_app
from app.database import SessionLocal
from app.models import Failure, Investigation, Job, Patch as PatchModel
from app.services.failure_states import transition_failure_status
from app.services.patches import test_patch


@celery_app.task(name="app.tasks.health_check")
def health_check():
    return {
        "status": "success",
        "message": "Celery worker is running",
    }


@celery_app.task(
    bind=True,
    name="app.tasks.investigate_failure",
)
def investigate_failure(self, job_id: int):
    db = SessionLocal()

    try:
        job = db.get(Job, job_id)

        if job is None:
            raise ValueError(f"Job {job_id} not found")

        investigation = db.get(
            Investigation,
            job.investigation_id,
        )

        if investigation is None:
            raise ValueError(
                f"Investigation for job {job_id} not found"
            )

        failure = db.get(
            Failure,
            investigation.failure_id,
        )

        if failure is None:
            raise ValueError(
                f"Failure for investigation {investigation.id} not found"
            )

        if failure.status == "new":
            transition_failure_status(
                failure,
                "investigating",
            )
        elif failure.status != "investigating":
            raise ValueError(
                f"Cannot investigate failure with status: {failure.status}"
            )

        # Step 1: Mark job and investigation as running.
        job.status = "running"
        job.progress = 10
        job.message = "Investigation started"

        investigation.status = "running"
        investigation.attempts += 1

        db.commit()

        # Step 2: Complete the initial rule-based investigation.
        investigation.evidence = {
            **(investigation.evidence or {}),
            "classification": investigation.category,
            "analysis_type": "rule_based",
        }

        investigation.status = "completed"

        job.status = "completed"
        job.progress = 100
        job.message = "Rule-based classification completed"

        db.commit()

        return {
            "job_id": job.id,
            "investigation_id": investigation.id,
            "status": "completed",
            "category": investigation.category,
        }

    except Exception:
        db.rollback()

        job = db.get(Job, job_id)

        if job is not None:
            investigation = db.get(
                Investigation,
                job.investigation_id,
            )

            job.status = "failed"
            job.message = "Investigation failed"

            if investigation is not None:
                investigation.status = "failed"

            db.commit()

        raise

    finally:
        db.close()


@celery_app.task(
    bind=True,
    name="app.tasks.test_patch_task",
)
def test_patch_task(self, job_id: int, patch_id: int):
    db = SessionLocal()

    try:
        job = db.get(Job, job_id)

        if job is None:
            raise ValueError(f"Job {job_id} not found")

        patch_record = db.get(PatchModel, patch_id)

        if patch_record is None:
            raise ValueError(f"Patch {patch_id} not found")

        job.status = "running"
        job.progress = 10
        job.message = "Patch testing started"
        db.commit()

        # Verify stored patch diff integrity.
        actual_hash = hashlib.sha256(
            patch_record.diff.encode("utf-8")
        ).hexdigest()

        if actual_hash != patch_record.diff_hash:
            raise ValueError("Patch diff integrity check failed")

        project_root = str(Path(__file__).resolve().parents[1])

        job.progress = 30
        job.message = "Executing patch in sandbox"
        db.commit()

        patch_record, result = test_patch(
            db=db,
            patch_id=patch_id,
            project_root=project_root,
        )

        if patch_record is None or result is None:
            raise ValueError(
                "Patch or its related failure data not found"
            )

        # Only move the failure to waiting_approval
        # when the patch tests pass.
        if result.passed:
            investigation = db.get(
                Investigation,
                patch_record.investigation_id,
            )

            if investigation is None:
                raise ValueError("Patch investigation not found")

            failure = db.get(
                Failure,
                investigation.failure_id,
            )

            if failure is None:
                raise ValueError("Related failure not found")

            transition_failure_status(
                failure,
                "waiting_approval",
            )

        patch_record.tests_after = {
            "status": "passed" if result.passed else "failed",
            "exit_code": result.exit_code,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "duration_seconds": result.duration_seconds,
        }

        job.status = "completed"
        job.progress = 100
        job.message = (
            "Patch tests passed"
            if result.passed
            else "Patch tests failed"
        )

        db.commit()

        return {
            "job_id": job.id,
            "patch_id": patch_id,
            "status": "passed" if result.passed else "failed",
        }

    except Exception:
        db.rollback()

        job = db.get(Job, job_id)

        if job is not None:
            job.status = "failed"
            job.progress = 100
            job.message = "Patch testing failed"
            db.commit()

        raise

    finally:
        db.close()
