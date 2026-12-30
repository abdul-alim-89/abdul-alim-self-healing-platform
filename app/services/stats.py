from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.failure import Failure
from app.models.investigation import Investigation


def get_failure_stats(db: Session) -> dict:
    total_failures = db.scalar(
        select(func.count(Failure.id))
    ) or 0

    status_rows = db.execute(
        select(
            Failure.status,
            func.count(Failure.id),
        ).group_by(Failure.status)
    ).all()

    failures_by_status = {
        status: count
        for status, count in status_rows
    }

    category_rows = db.execute(
        select(
            Investigation.category,
            func.count(func.distinct(Investigation.failure_id)),
        )
        .group_by(Investigation.category)
    ).all()

    failures_by_category = {
        category: count
        for category, count in category_rows
    }

    categorized_failure_ids = select(
        Investigation.failure_id
    ).distinct()

    uncategorized_count = db.scalar(
        select(func.count(Failure.id)).where(
            Failure.id.not_in(categorized_failure_ids)
        )
    ) or 0

    if uncategorized_count:
        failures_by_category["uncategorized"] = uncategorized_count

    return {
        "total_failures": total_failures,
        "failures_by_status": failures_by_status,
        "failures_by_category": failures_by_category,
    }