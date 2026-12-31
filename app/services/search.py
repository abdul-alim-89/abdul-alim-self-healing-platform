from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.code_chunk import CodeChunk
from app.models.patch import Patch
from app.models.investigation import Investigation
from app.models.failure import Failure
from app.models.approval import Approval


def search_code_chunks(
    db: Session,
    query: str,
    repo: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    search_term = f"%{query.strip()}%"

    filters = [
        CodeChunk.text.ilike(search_term)
        | CodeChunk.symbol.ilike(search_term)
        | CodeChunk.path.ilike(search_term)
    ]

    if repo:
        filters.append(CodeChunk.repo == repo)

    total = db.scalar(
        select(func.count(CodeChunk.id)).where(*filters)
    ) or 0

    statement = (
        select(CodeChunk)
        .where(*filters)
        .order_by(CodeChunk.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    items = db.scalars(statement).all()

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }


def search_past_fixes(
    db: Session,
    query: str,
    repo: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    search_term = f"%{query.strip()}%"

    filters = [
        Approval.decision == "approve",
        Approval.diff_hash == Patch.diff_hash,
        (
            Patch.diff.ilike(search_term)
            | Investigation.cause.ilike(search_term)
            | Investigation.category.ilike(search_term)
        ),
    ]

    if repo:
        filters.append(Failure.repo == repo)

    base_query = (
        select(
            Patch.id,
            Failure.repo,
            Failure.commit_sha,
            Patch.diff_hash,
            Patch.diff,
            Patch.risk,
            Investigation.cause,
        )
        .join(
            Investigation,
            Patch.investigation_id == Investigation.id,
        )
        .join(
            Failure,
            Investigation.failure_id == Failure.id,
        )
        .join(
            Approval,
            Approval.patch_id == Patch.id,
        )
        .where(*filters)
    )

    total = db.scalar(
        select(func.count(func.distinct(Patch.id)))
        .select_from(Patch)
        .join(
            Investigation,
            Patch.investigation_id == Investigation.id,
        )
        .join(
            Failure,
            Investigation.failure_id == Failure.id,
        )
        .join(
            Approval,
            Approval.patch_id == Patch.id,
        )
        .where(*filters)
    ) or 0

    items = db.execute(
        base_query
        .order_by(Patch.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).mappings().all()

    return {
        "items": [dict(item) for item in items],
        "total": total,
    }