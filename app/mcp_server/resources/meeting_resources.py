import json
from uuid import UUID

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from sqlalchemy import select

from app.database.models.intelligence import (
    ActionItem,
    MeetingDecision,
    MeetingSummary,
)
from app.database.models.meeting import Meeting, MeetingAttendee
from app.database.models.transcript import Transcript
from app.database.session import AsyncSessionLocal
from app.mcp_server.dependencies import get_authenticated_mcp_user


def register_meeting_resources(mcp: MCPServer) -> None:
    """Expose read-only context for meetings owned by the MCP caller."""

    @mcp.resource(
        "recallo://meetings/{meeting_id}",
        name="meeting_context",
        title="Meeting context",
        description=(
            "Read one of the authenticated user's meetings, including its "
            "attendees, summary, decisions, and action items."
        ),
        mime_type="application/json",
    )
    async def meeting_context(meeting_id: str, ctx: Context) -> str:
        """Return one user's meeting details and saved meeting intelligence."""

        try:
            parsed_meeting_id = UUID(meeting_id)
        except ValueError as exc:
            raise ValueError("A valid meeting ID is required.") from exc

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(ctx, db)

            meeting = await db.scalar(
                select(Meeting).where(
                    Meeting.id == parsed_meeting_id,
                    Meeting.owner_id == user.id,
                )
            )
            if meeting is None:
                # Do not reveal whether another user's meeting ID exists.
                raise ValueError("Meeting not found.")

            attendees = (
                await db.scalars(
                    select(MeetingAttendee)
                    .where(MeetingAttendee.meeting_id == meeting.id)
                    .order_by(MeetingAttendee.email.asc())
                )
            ).all()
            summary = await db.scalar(
                select(MeetingSummary).where(
                    MeetingSummary.meeting_id == meeting.id
                )
            )
            decisions = (
                await db.scalars(
                    select(MeetingDecision)
                    .where(MeetingDecision.meeting_id == meeting.id)
                    .order_by(MeetingDecision.created_at.asc())
                )
            ).all()
            action_items = (
                await db.scalars(
                    select(ActionItem)
                    .where(ActionItem.meeting_id == meeting.id)
                    .order_by(ActionItem.created_at.asc())
                )
            ).all()
            transcripts = (
                await db.scalars(
                    select(Transcript)
                    .where(
                        Transcript.meeting_id == meeting.id,
                        Transcript.owner_id == user.id,
                    )
                    .order_by(Transcript.received_at.asc())
                )
            ).all()

            payload = {
                "meeting": {
                    "id": str(meeting.id),
                    "title": meeting.title,
                    "description": meeting.description,
                    "start_at": meeting.start_at.isoformat(),
                    "end_at": meeting.end_at.isoformat(),
                    "timezone": meeting.timezone,
                    "status": meeting.status,
                    "google_meet_url": meeting.google_meet_url,
                },
                "attendees": [
                    {
                        "display_name": attendee.display_name,
                        "email": attendee.email,
                        "rsvp_status": attendee.rsvp_status,
                    }
                    for attendee in attendees
                ],
                "summary": summary.summary_text if summary else None,
                "transcripts": [
                    {
                        "id": str(transcript.id),
                        "uri": f"recallo://transcripts/{transcript.id}",
                        "meeting_title": transcript.meeting_title,
                        "processing_status": transcript.processing_status,
                        "received_at": transcript.received_at.isoformat(),
                    }
                    for transcript in transcripts
                ],
                "decisions": [
                    {
                        "id": str(item.id),
                        "text": item.decision_text,
                        "created_at": (
                            item.created_at.isoformat()
                            if item.created_at else None
                        ),
                    }
                    for item in decisions
                ],
                "action_items": [
                    {
                        "id": str(item.id),
                        "description": item.description,
                        "assignee_name": item.assignee_name,
                        "assignee_email": item.assignee_email,
                        "due_date": (
                            item.due_date.isoformat()
                            if item.due_date else None
                        ),
                        "status": item.status,
                        "confidence": item.confidence,
                    }
                    for item in action_items
                ],
            }

        return json.dumps(payload, ensure_ascii=False)
