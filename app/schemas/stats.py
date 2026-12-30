from pydantic import BaseModel


class FailureStatsResponse(BaseModel):
    total_failures: int
    failures_by_status: dict[str, int]
    failures_by_category: dict[str, int]