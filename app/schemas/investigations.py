from pydantic import BaseModel, Field

class InvestigationAcceptedResponse(BaseModel):
    failure_id: int
    job_id: int
    status: str


class InvestigationResponse(BaseModel):
    id: str
    failure_id: str
    category: str
    cause: str | None = None
    evidence: dict = Field(default_factory=dict)
    attempts: int
    status: str
    created_at: str
    updated_at: str