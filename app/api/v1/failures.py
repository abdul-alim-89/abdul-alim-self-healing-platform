
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.auth.ci import verify_ci_token
from app.models import Failure
from app.schemas.failures import FailureCreateRequest
from app.services.failures import ingest_failure
from typing import Annotated

from fastapi import Query
from app.auth.dependencies import require_roles
from app.models import User
from app.schemas.failures import FailureListResponse, FailureSummaryResponse
from app.services.failures import list_failures
from app.schemas.failures import FailureDetailResponse
from app.services.failures import get_failure
from uuid import uuid4

from fastapi import Header
from sqlalchemy.exc import IntegrityError

from app.schemas.investigations import InvestigationAcceptedResponse
from app.services.investigations import (
    create_investigation,
    get_investigations_for_failure,
)
from app.services.jobs import (
    create_job,
    get_job_by_idempotency_key,
)
from app.tasks import investigate_failure
from app.models import Investigation
from datetime import date
from fastapi import Request
from app.services.audit import create_audit_log
import hashlib
import json
import time

router = APIRouter(prefix="/failures", tags=["Failures"])


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
)
def create_failure(
    request: FailureCreateRequest,
    db: Session = Depends(get_db),
    _: None = Depends(verify_ci_token),
):
    try:
        failure: Failure = ingest_failure(
            db=db,
            repo=request.repo,
            commit_sha=request.commit_sha,
            test_name=request.test_name,
            log=request.log,
            duration_ms=request.duration_ms,
        )

        return {
            "failure_id": str(failure.id),
            "status": failure.status,
            "seen_count": failure.seen_count,
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )


@router.get(
    "",
    response_model=FailureListResponse,
)
def get_failures(
    status_filter: str | None = Query(
        default=None,
        alias="status",
        pattern=(
            "^(new|investigating|waiting_approval|"
            "pr_opened|merged|rejected|not_fixable|duplicate)$"
        ),
    ),
    repo: str | None = Query(default=None, max_length=255),
    category: str | None = Query(default=None, max_length=100),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("developer")),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="date_from cannot be later than date_to.",
        )

    failures, total = list_failures(
        db=db,
        status_filter=status_filter,
        repo=repo,
        category=category,
        date_from=date_from,
        date_to=date_to,
        page=page,
        page_size=page_size,
    )

    items = [
        FailureSummaryResponse(
            id=str(failure.id),
            repo=failure.repo,
            commit_sha=failure.commit_sha,
            fingerprint=failure.fingerprint,
            error_type=failure.error_type,
            file=failure.file,
            line=failure.line,
            status=failure.status,
            seen_count=failure.seen_count,
            created_at=failure.created_at.isoformat(),
        )
        for failure in failures
    ]

    return FailureListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
    )

@router.get(
    "/{failure_id}",
    response_model=FailureDetailResponse,
)
def get_failure_detail(
    failure_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("developer")),
):
    failure = get_failure(
        db=db,
        failure_id=failure_id,
    )

    if failure is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Failure not found.",
        )

    investigations = get_investigations_for_failure(
        db=db,
        failure_id=failure_id,
    )

    latest_investigation = (
        investigations[-1] if investigations else None
    )

    evidence = (
        latest_investigation.evidence or {}
        if latest_investigation
        else {}
    )

    error_message = (
        latest_investigation.cause
        if latest_investigation and latest_investigation.cause
        else "No error message was stored for this failure."
    )

    history = [
        {
            "id": str(investigation.id),
            "status": investigation.status,
            "message": (
                investigation.cause
                or f"Investigation category: {investigation.category}"
            ),
            "created_at": investigation.created_at.isoformat(),
        }
        for investigation in investigations
    ]

    return FailureDetailResponse(
        id=str(failure.id),
        repo=failure.repo,
        commit_sha=failure.commit_sha,
        fingerprint=failure.fingerprint,
        error_type=failure.error_type,
        file_path=failure.file,
        line=failure.line,
        status=failure.status,
        seen_count=failure.seen_count,
        created_at=failure.created_at.isoformat(),
        error_message=error_message,
        evidence=evidence,
        history=history,
    )

@router.post(
    "/{failure_id}/investigate",
    response_model=InvestigationAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_investigation(
    failure_id: int,
    request: Request,
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key", min_length=1, max_length=255),
    ],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("developer")),
):
    start_time = time.perf_counter()
    # 1. Check whether this request was already processed
    existing_job = get_job_by_idempotency_key(
        db,
        idempotency_key,
    )

    if existing_job is not None:
        existing_investigation = db.get(
            Investigation,
            existing_job.investigation_id,
        )

        if (
            existing_investigation is None
            or existing_investigation.failure_id != failure_id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key is already used by another request.",
            )

        return InvestigationAcceptedResponse(
            failure_id=failure_id,
            job_id=existing_job.id,
            status=existing_job.status,
        )

    # 2. Verify failure exists
    failure = db.get(Failure, failure_id)

    if failure is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Failure not found.",
        )

    # 3. Create investigation and job in one transaction
    celery_task_id = str(uuid4())

    try:
        investigation = create_investigation(
            db,
            failure_id,
        )

        job = create_job(
            db=db,
            celery_task_id=celery_task_id,
            investigation_id=investigation.id,
            idempotency_key=idempotency_key,
        )

        db.commit()
        db.refresh(job)

    except IntegrityError:
        db.rollback()

        # Another concurrent request may have created this key.
        existing_job = get_job_by_idempotency_key(
            db,
            idempotency_key,
        )

        if existing_job is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Could not create investigation job.",
            )

        existing_investigation = db.get(
            Investigation,
            existing_job.investigation_id,
        )

        if (
            existing_investigation is None
            or existing_investigation.failure_id != failure_id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key is already used by another request.",
            )

        return InvestigationAcceptedResponse(
            failure_id=failure_id,
            job_id=existing_job.id,
            status=existing_job.status,
        )

    except Exception:
        db.rollback()
        raise

    # 4. Dispatch background task after database commit
    try:
        investigate_failure.apply_async(
            args=[job.id],
            task_id=celery_task_id,
        )

    except Exception:
        job.status = "failed"
        job.message = "Failed to dispatch investigation task"

        investigation.status = "failed"
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Investigation job could not be dispatched.",
        )
    # 5. Create audit log
    audit_arguments = {
        "failure_id": failure_id,
        "investigation_id": investigation.id,
        "job_id": job.id,
    }

    arguments_hash = hashlib.sha256(
        json.dumps(
            audit_arguments,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()

    actor = current_user.username
    duration_ms = round(
        (time.perf_counter() - start_time) * 1000
    )

    create_audit_log(
        db=db,
        request_id=request.state.request_id,
        actor=actor,
        tool="start_investigation",
        arguments_hash=arguments_hash,
        result="success",
        duration_ms=duration_ms,
    )
    # 5. Return HTTP 202
    return InvestigationAcceptedResponse(
        failure_id=failure_id,
        job_id=job.id,
        status="pending",
    )
