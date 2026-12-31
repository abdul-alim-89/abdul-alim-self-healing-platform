
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core.log_parser import parse_log_text
from core.fingerprint import generate_fingerprint
from sqlalchemy import select
from datetime import date, datetime, time, timezone
from sqlalchemy import func, select
from app.models import Failure, TestRun, Investigation

def ingest_failure(
    db: Session,
    repo: str,
    commit_sha: str,
    test_name: str,
    log: str,
    duration_ms: int | None = None,
) -> Failure:
    try:
        # 1. Parse incoming CI log
        parsed_failure = parse_log_text(log)

        # 2. Generate stable fingerprint
        fingerprint = generate_fingerprint(parsed_failure)

        # 3. Insert failure or update existing failure
        statement = insert(Failure).values(
            fingerprint=fingerprint,
            repo=repo,
            commit_sha=commit_sha,
            error_type=parsed_failure.error_type,
            file=parsed_failure.file_path,
            line=parsed_failure.line_number,
            status="new",
            seen_count=1,
        )

        statement = statement.on_conflict_do_update(
            index_elements=[
                Failure.fingerprint,
                Failure.commit_sha,
            ],
            set_={
                "seen_count": Failure.seen_count + 1,
                "updated_at": func.now(),
            },
        ).returning(Failure)

        failure = db.scalars(statement).one()

        # 4. Save corresponding test run
        test_run = TestRun(
        commit_sha=commit_sha,
        test_name=test_name,
        result="failed",
        duration_ms=duration_ms,
    )

        db.add(test_run)

        # 5. Commit both records together
        db.commit()
        db.refresh(failure)

        return failure

    except Exception:
        db.rollback()
        raise

def list_failures(
    db: Session,
    status_filter: str | None = None,
    repo: str | None = None,
    category: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Failure], int]:

    query = select(Failure)
    count_query = select(func.count(func.distinct(Failure.id))).select_from(
        Failure
    )

    if status_filter:
        query = query.where(Failure.status == status_filter)
        count_query = count_query.where(Failure.status == status_filter)

    if repo:
        query = query.where(Failure.repo == repo)
        count_query = count_query.where(Failure.repo == repo)

    if category:
        query = query.join(
            Investigation,
            Investigation.failure_id == Failure.id,
        ).where(Investigation.category == category)

        count_query = count_query.join(
            Investigation,
            Investigation.failure_id == Failure.id,
        ).where(Investigation.category == category)

    if date_from:
        start_datetime = datetime.combine(
            date_from,
            time.min,
            tzinfo=timezone.utc,
        )
        query = query.where(Failure.created_at >= start_datetime)
        count_query = count_query.where(Failure.created_at >= start_datetime)

    if date_to:
        end_datetime = datetime.combine(
            date_to,
            time.max,
            tzinfo=timezone.utc,
        )
        query = query.where(Failure.created_at <= end_datetime)
        count_query = count_query.where(Failure.created_at <= end_datetime)

    total = db.scalar(count_query) or 0

    query = (
        query
        .distinct()
        .order_by(Failure.created_at.desc(), Failure.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    failures = list(db.scalars(query).all())

    return failures, total
    
def get_failure(
    db: Session,
    failure_id: int,
) -> Failure | None:
    return db.get(Failure, failure_id)