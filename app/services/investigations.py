
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Failure, Investigation
from core.classifier import classify_failure
from core.models import Failure as CoreFailure


def create_investigation(
    db: Session,
    failure_id: int,
) -> Investigation | None:
    failure = db.get(Failure, failure_id)

    if failure is None:
        return None

    core_failure = CoreFailure(
        error_type=failure.error_type,
        message="",
        file_path=failure.file,
        line_number=failure.line,
        function_name="",
        test_name="",
    )

    category = classify_failure(core_failure)

    evidence = {
        "repo": failure.repo,
        "commit_sha": failure.commit_sha,
        "fingerprint": failure.fingerprint,
        "error_type": failure.error_type,
        "file": failure.file,
        "line": failure.line,
    }

    investigation = Investigation(
        failure_id=failure.id,
        category=category,
        cause=None,
        evidence=evidence,
        attempts=0,
        status="pending",
    )

    db.add(investigation)
    db.flush()

    return investigation

def get_investigations_for_failure(
    db: Session,
    failure_id: int,
) -> list[Investigation]:
    statement = (
        select(Investigation)
        .where(Investigation.failure_id == failure_id)
        .order_by(
            Investigation.created_at.asc(),
            Investigation.id.asc(),
        )
    )

    return list(db.scalars(statement).all())
