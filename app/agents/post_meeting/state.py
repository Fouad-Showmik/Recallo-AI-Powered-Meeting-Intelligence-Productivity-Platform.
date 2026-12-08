
from dataclasses import dataclass
from typing import Any, Literal, TypedDict

from sqlalchemy.ext.asyncio import AsyncSession


PostMeetingStatus = Literal[
    "pending",
    "processing",
    "completed",
    "failed",
    "skipped",
]

#Input accepted when starting transcript processing.
class PostMeetingInputState(TypedDict):

    transcript_id: str

#State shared between post-meeting graph nodes.
class PostMeetingState(TypedDict, total=False):

    transcript_id: str
    meeting_id: str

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

#Dependencies supplied when executing the graph.
@dataclass
class PostMeetingRuntimeContext:
    db: AsyncSession
