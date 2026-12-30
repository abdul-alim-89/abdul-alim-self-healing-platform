from typing import Literal

from pydantic import BaseModel, Field


class PatchTestRequest(BaseModel):
    patch_id: str = Field(min_length=1)
    base_commit_sha: str = Field(
        min_length=7,
        max_length=40,
        pattern=r"^[a-fA-F0-9]+$",
    )


class PatchTestResponse(BaseModel):
    patch_id: str
    status: Literal["queued", "running", "passed", "failed", "rejected"]
    job_id: str | None = None
    message: str


class PatchDecisionRequest(BaseModel):
    decision: Literal["approve", "reject"]
    comment: str = Field(default="", max_length=2000)


class PatchDecisionResponse(BaseModel):
    patch_id: str
    decision: Literal["approve", "reject"]
    reviewer_id: str
    status: str
    comment: str
