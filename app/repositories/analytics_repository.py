from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.meeting import Meeting
from app.database.models.transcript import Transcript
from app.database.models.intelligence import ActionItem


async def get_analytics_rows(
    db: AsyncSession,
    owner_id: UUID,
    start_at: datetime,
    end_at: datetime,
) -> dict:
    """
    Retrieve analytics source data for one authenticated user
    within a meeting date range.

    All queries are scoped through the meeting owner.
    """

    meeting_result = await db.execute(
        select(
            Meeting.start_at,
            Meeting.end_at,
            Meeting.status,
        ).where(
            Meeting.owner_id == owner_id,
            Meeting.start_at >= start_at,
            Meeting.start_at < end_at,
        )
    )

    meetings = list(meeting_result.all())

    transcript_result = await db.scalars(
        select(Transcript.processing_status)
        .join(
            Meeting,
            Transcript.meeting_id == Meeting.id,
        )
        .where(
            Transcript.owner_id == owner_id,
            Meeting.owner_id == owner_id,
            Meeting.start_at >= start_at,
            Meeting.start_at < end_at,
        )
    )

    transcript_statuses = list(transcript_result.all())

    action_result = await db.execute(
        select(
            ActionItem.assignee_name,
            ActionItem.assignee_email,
            ActionItem.due_date,
            ActionItem.status,
        )
        .join(
            Meeting,
            ActionItem.meeting_id == Meeting.id,
        )
        .where(
            Meeting.owner_id == owner_id,
            Meeting.start_at >= start_at,
            Meeting.start_at < end_at,
        )
    )

    action_items = list(action_result.all())

    return {
        "meetings": meetings,
        "transcript_statuses": transcript_statuses,
        "action_items": action_items,
    }
