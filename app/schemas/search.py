from pydantic import BaseModel, ConfigDict, Field


class CodeChunkSearchResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    repo: str
    commit_sha: str
    path: str
    symbol: str
    start_line: int
    end_line: int
    text: str


class CodeSearchResponse(BaseModel):
    items: list[CodeChunkSearchResult]
    total: int
    page: int
    page_size: int


class CodeSearchQuery(BaseModel):
    q: str = Field(min_length=1, max_length=500)
    repo: str | None = Field(default=None, max_length=255)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)