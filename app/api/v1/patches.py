
from typing import Annotated
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    status,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.models import Patch, Investigation, Failure, User
from app.schemas.patches import PatchTestRequest, PatchTestResponse
from app.services.jobs import (
    create_job,
    get_job_by_idempotency_key,
)
from app.tasks import test_patch_task
from app.services.approvals import create_approval
from app.schemas.patches import PatchDecisionRequest, PatchDecisionResponse
from app.services.failure_states import transition_failure_status

router = APIRouter(prefix="/patches", tags=["Patches"])


@router.post(
    "/{patch_id}/test",
    response_model=PatchTestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_patch_test(
    patch_id: int,
    request: PatchTestRequest,
    idempotency_key: Annotated[
        str,
        Header(alias="Idempotency-Key", min_length=1, max_length=255),
    ],
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("developer")),
):
    # 1. Fetch patch
    patch_record = db.get(Patch, patch_id)

    if patch_record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patch not found.",
        )

    # 2. Fetch related investigation and failure
    investigation = db.get(
        Investigation,
        patch_record.investigation_id,
    )

    if investigation is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Patch investigation not found.",
        )

    failure = db.get(
        Failure,
        investigation.failure_id,
    )

    if failure is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Related failure not found.",
        )

    # 3. Verify base commit
    if request.base_commit_sha.lower() != failure.commit_sha.lower():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Base commit does not match the failure commit.",
        )

    # 4. Check idempotency key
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
            or existing_investigation.id != investigation.id
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Idempotency key is already used by another request.",
            )

        if existing_job.status == "completed":
            result = patch_record.tests_after or {}
            response_status = result.get("status", "failed")

        elif existing_job.status == "running":
            response_status = "running"

        elif existing_job.status == "failed":
            response_status = "failed"

        else:
            response_status = "queued"

        return PatchTestResponse(
            patch_id=str(patch_id),
            status=response_status,
            job_id=str(existing_job.id),
            message=existing_job.message or "Patch test already queued.",
        )

    # 5. Create database job
    celery_task_id = str(uuid4())

    try:
        job = create_job(
            db=db,
            celery_task_id=celery_task_id,
            investigation_id=investigation.id,
            message="Patch testing queued",
            idempotency_key=idempotency_key,
        )

        db.commit()
        db.refresh(job)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Idempotency key was concurrently used.",
        )

    except Exception:
        db.rollback()
        raise

    # 6. Dispatch Celery task
    try:
        test_patch_task.apply_async(
            args=[job.id, patch_id],
            task_id=celery_task_id,
        )

    except Exception:
        job.status = "failed"
        job.message = "Failed to dispatch patch testing task"
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Patch testing job could not be dispatched.",
        )

    # 7. Return HTTP 202
    return PatchTestResponse(
        patch_id=str(patch_id),
        status="queued",
        job_id=str(job.id),
        message="Patch testing job queued successfully.",
    )


@router.post(
    "/{patch_id}/decision",
    response_model=PatchDecisionResponse,
    status_code=status.HTTP_201_CREATED,
)
def decide_patch(
    patch_id: int,
    request: PatchDecisionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("reviewer")),
):
    from app.models import Approval

    # 1. Fetch patch
    patch_record = db.get(Patch, patch_id)

    if patch_record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Patch not found.",
        )

    # 2. Verify patch testing
    tests_after = patch_record.tests_after or {}

    if tests_after.get("status") != "passed":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only patches with passed tests can be approved or rejected.",
        )

    # 3. Fetch investigation
    investigation = db.get(
        Investigation,
        patch_record.investigation_id,
    )

    if investigation is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Patch investigation not found.",
        )

    # 4. Fetch related failure
    failure = db.get(
        Failure,
        investigation.failure_id,
    )

    if failure is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Related failure not found.",
        )

    # 5. Verify failure state
    if failure.status != "waiting_approval":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Failure must be waiting for approval.",
        )

    # 6. Prevent duplicate decisions
    existing_approval = (
        db.query(Approval)
        .filter(Approval.patch_id == patch_id)
        .first()
    )

    if existing_approval is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A decision already exists for this patch.",
        )

    # 7. Save reviewer decision
    try:
        approval = create_approval(
            db=db,
            patch=patch_record,
            reviewer_id=current_user.id,
            decision=request.decision,
            reason=request.comment or None,
        )

        # Stage 2: rejection ends the failure workflow.
        # Approval is recorded, but PR creation belongs
        # to a later stage.
        if request.decision == "reject":
            transition_failure_status(
                failure,
                "rejected",
            )

        db.commit()
        db.refresh(approval)

    except Exception:
        db.rollback()
        raise

    return PatchDecisionResponse(
        patch_id=str(patch_id),
        decision=approval.decision,
        reviewer_id=str(current_user.id),
        status=failure.status,
        comment=approval.reason or "",
    )
