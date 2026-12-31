from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def get_audit_logs(
    db: Session,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    total = db.scalar(
        select(func.count(AuditLog.id))
    ) or 0

    logs = db.scalars(
        select(AuditLog)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": logs,
    }

def create_audit_log(
    db: Session,
    request_id: str,
    actor: str,
    tool: str,
    arguments_hash: str,
    result: str,
    duration_ms: int,
) -> AuditLog:
    audit_log = AuditLog(
        request_id=request_id,
        actor=actor,
        tool=tool,
        arguments_hash=arguments_hash,
        result=result,
        duration_ms=duration_ms,
    )

    db.add(audit_log)
    db.commit()
    db.refresh(audit_log)

    return audit_log