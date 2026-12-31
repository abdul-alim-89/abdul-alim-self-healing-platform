from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.schemas.search import CodeSearchResponse
from app.services.search import (
    search_code_chunks,
    search_past_fixes,
)


router = APIRouter(
    prefix="/search",
    tags=["Search"],
)


@router.get(
    "",
    response_model=CodeSearchResponse,
)
def search_code(
    q: str = Query(..., min_length=1, max_length=500),
    repo: str | None = Query(default=None, max_length=255),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("developer")),
):
    code_results = search_code_chunks(
        db=db,
        query=q,
        repo=repo,
        page=page,
        page_size=page_size,
    )

    fix_results = search_past_fixes(
        db=db,
        query=q,
        repo=repo,
        page=page,
        page_size=page_size,
    )

    return {
        "items": code_results["items"],
        "fixes": fix_results["items"],
        "total": code_results["total"],
        "fixes_total": fix_results["total"],
        "page": page,
        "page_size": page_size,
    }