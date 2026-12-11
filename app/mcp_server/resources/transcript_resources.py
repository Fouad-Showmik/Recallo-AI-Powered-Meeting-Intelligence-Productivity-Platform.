import json
from uuid import UUID

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from sqlalchemy import select

from app.database.models.meeting import Meeting
from app.database.models.transcript import Transcript
from app.database.session import AsyncSessionLocal
from app.mcp_server.dependencies import get_authenticated_mcp_user


def register_transcript_resources(mcp: MCPServer) -> None:
    """Expose read-only transcript context for the authenticated caller."""

    @mcp.resource(
        "recallo://transcripts/{transcript_id}",
        name="transcript_context",
        title="Transcript context",
        description=(
            "Read a transcript owned by the authenticated user, including "
            "its raw content and processing metadata."
        ),
        mime_type="application/json",
    )
    async def transcript_context(transcript_id: str, ctx: Context) -> str:
        """Return the transcript content and its linked meeting context."""

        try:
            parsed_transcript_id = UUID(transcript_id)
        except ValueError as exc:
            raise ValueError("A valid transcript ID is required.") from exc

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(ctx, db)

            transcript = await db.scalar(
                select(Transcript).where(
                    Transcript.id == parsed_transcript_id,
                    Transcript.owner_id == user.id,
                )
            )
            if transcript is None:
                # Do not reveal whether another user's transcript ID exists.
                raise ValueError("Transcript not found.")

            linked_meeting = None
            if transcript.meeting_id is not None:
                meeting = await db.scalar(
                    select(Meeting).where(
                        Meeting.id == transcript.meeting_id,
                        Meeting.owner_id == user.id,
                    )
                )
                if meeting is not None:
                    linked_meeting = {
                        "id": str(meeting.id),
                        "title": meeting.title,
                        "start_at": meeting.start_at.isoformat(),
                        "end_at": meeting.end_at.isoformat(),
                        "status": meeting.status,
                    }

            payload = {
                "transcript": {
                    "id": str(transcript.id),
                    "meeting_id": (
                        str(transcript.meeting_id)
                        if transcript.meeting_id else None
                    ),
                    "meeting_title": transcript.meeting_title,
                    "meeting_platform": transcript.meeting_platform,
                    "provider": transcript.provider,
                    "started_at": (
                        transcript.started_at.isoformat()
                        if transcript.started_at else None
                    ),
                    "ended_at": (
                        transcript.ended_at.isoformat()
                        if transcript.ended_at else None
                    ),
                    "received_at": transcript.received_at.isoformat(),
                    "resource_uri": f"recallo://transcripts/{transcript.id}",
                    "processing_status": transcript.processing_status,
                    "raw_transcript": transcript.raw_transcript,
                    "chat_messages": transcript.chat_messages,
                },
                "meeting": linked_meeting,
            }

        return json.dumps(payload, ensure_ascii=False)
