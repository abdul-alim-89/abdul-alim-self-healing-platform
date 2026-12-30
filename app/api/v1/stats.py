from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import require_roles
from app.database import get_db
from app.schemas.stats import FailureStatsResponse
from app.services.stats import get_failure_stats


router = APIRouter(
    prefix="/stats",
    tags=["Statistics"],
)


@router.get(
    "",
    response_model=FailureStatsResponse,
)
def get_stats(
    db: Session = Depends(get_db),
    current_user=Depends(require_roles("developer")),
):
    return get_failure_stats(db)