
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class InvestigationRequest(BaseModel):
    force: bool = False


class JobResponse(BaseModel):
    id: int
    investigation_id: int | None = None
    status: str
    progress: int = Field(ge=0, le=100)
    message: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JobCreatedResponse(BaseModel):
    job_id: int
    investigation_id: int
    status: str
