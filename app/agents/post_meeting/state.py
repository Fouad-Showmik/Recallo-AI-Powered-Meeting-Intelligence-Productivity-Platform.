from dataclasses import dataclass
from typing import Any, Literal, NotRequired, TypedDict

from sqlalchemy.ext.asyncio import AsyncSession

PostMeetingStatus = Literal[
    "pending",
    "processing",
    "completed",
    "failed",
    "skipped",
]


class PostMeetingInputState(TypedDict):
    transcript_id: str
    already_claimed: NotRequired[bool]


class PostMeetingState(TypedDict, total=False):
    transcript_id: str
    meeting_id: str

    # Indicates whether a background worker has already claimed this transcript.
    already_claimed: bool

    # Transcript information
    transcript_text: str
    meeting_title: str
    meeting_started_at: str | None
    timezone: str

    # Generated transcript chunks and embeddings
    chunks: list[dict[str, Any]]

    # Extracted intelligence
    intelligence: dict[str, Any]

    # Processing information
    processing_status: PostMeetingStatus
    error_message: str | None

    # Final processing result
    summary_generated: bool
    decisions_count: int
    action_items_count: int


@dataclass
class PostMeetingRuntimeContext:
    db: AsyncSession
