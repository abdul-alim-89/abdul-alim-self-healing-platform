
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Job


def create_job(
    db: Session,
    celery_task_id: str,
    investigation_id: int | None = None,
    message: str | None = "Job queued",
    idempotency_key: str | None = None,
) -> Job:
    try:
        job = Job(
            celery_task_id=celery_task_id,
            investigation_id=investigation_id,
            idempotency_key=idempotency_key,
            status="pending",
            progress=0,
            message=message,
        )

        db.add(job)
        db.flush()

        return job

    except Exception:
        db.rollback()
        raise


def update_job_status(
    db: Session,
    job_id: int,
    status: str,
    progress: int,
    message: str | None = None,
) -> Job | None:
    try:
        job = db.get(Job, job_id)

        if job is None:
            return None

        job.status = status
        job.progress = progress
        job.message = message

        db.commit()
        db.refresh(job)

        return job

    except Exception:
        db.rollback()
        raise


def get_job(
    db: Session,
    job_id: int,
) -> Job | None:
    return db.scalar(
        select(Job).where(Job.id == job_id)
    )

def get_job_by_idempotency_key(
    db: Session,
    idempotency_key: str,
) -> Job | None:
    return db.scalar(
        select(Job).where(
            Job.idempotency_key == idempotency_key
        )
    )
