from datetime import datetime
from pydantic import BaseModel, Field


class MeetingMemorySearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
    limit: int = Field(default=5, ge=1, le=10)


class MeetingMemoryResult(BaseModel):
    chunk_id: str
    transcript_id: str
    meeting_id: str
    meeting_title: str
    meeting_start_at: datetime | None
    chunk_index: int
    content: str
    cosine_similarity: float


class MeetingMemorySearchResponse(BaseModel):
    query: str
    results: list[MeetingMemoryResult]
    total: int
