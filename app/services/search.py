from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.code_chunk import CodeChunk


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

    offset = (page - 1) * page_size

    statement = (
        select(CodeChunk)
        .where(*filters)
        .order_by(CodeChunk.id.desc())
        .offset(offset)
        .limit(page_size)
    )

    items = db.scalars(statement).all()

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
    }