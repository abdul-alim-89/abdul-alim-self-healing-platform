from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.schemas.search import CodeSearchResponse
from app.services.search import search_code_chunks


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
    return search_code_chunks(
        db=db,
        query=q,
        repo=repo,
        page=page,
        page_size=page_size,
    )