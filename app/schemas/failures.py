from pydantic import BaseModel, Field


class FailureCreateRequest(BaseModel):
    repo: str = Field(min_length=1, max_length=255)
    commit_sha: str = Field(
        min_length=7,
        max_length=40,
        pattern=r"^[a-fA-F0-9]+$",
    )
    test_name: str = Field(min_length=1, max_length=255)
    log: str = Field(min_length=1)
    duration_ms: int | None = Field(default=None, ge=0)


class FailureAcceptedResponse(BaseModel):
    failure_id: str
    job_id: str
    status: str
    seen_count: int = Field(ge=1)


class FailureSummaryResponse(BaseModel):
    id: str
    repo: str
    commit_sha: str
    fingerprint: str
    error_type: str
    file: str | None = None
    line: int | None = None
    status: str
    seen_count: int
    created_at: str


class FailureListResponse(BaseModel):
    items: list[FailureSummaryResponse]
    total: int
    page: int
    page_size: int


class InvestigationHistoryItem(BaseModel):
    id: str
    status: str
    message: str
    created_at: str


class FailureDetailResponse(FailureSummaryResponse):
    fingerprint: str
    error_type: str
    error_message: str
    file_path: str | None = None
    function_name: str | None = None
    evidence: dict = Field(default_factory=dict)
    history: list[InvestigationHistoryItem] = Field(default_factory=list)
