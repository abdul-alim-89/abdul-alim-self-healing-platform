from app.celery_app import celery_app


@celery_app.task(name="app.tasks.health_check")
def health_check():
    return {
        "status": "success",
        "message": "Celery worker is running",
    }

from app.database import SessionLocal
from app.models import Job, Investigation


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

        # Step 1: Mark job as running
        job.status = "running"
        job.progress = 10
        job.message = "Investigation started"

        investigation.status = "running"
        investigation.attempts += 1

        db.commit()

        # Step 2: Complete the initial rule-based investigation
        investigation.evidence = {
            **investigation.evidence,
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