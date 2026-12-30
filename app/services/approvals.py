from sqlalchemy.orm import Session

from app.models import Approval, Patch


def create_approval(
    db: Session,
    patch: Patch,
    reviewer_id: int,
    decision: str,
    reason: str | None = None,
) -> Approval:
    approval = Approval(
        patch_id=patch.id,
        diff_hash=patch.diff_hash,
        decided_by=reviewer_id,
        decision=decision,
        reason=reason,
    )

    db.add(approval)
    db.flush()

    return approval