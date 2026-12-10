import logging
from datetime import datetime
from uuid import UUID

from langgraph.runtime import Runtime
from sqlalchemy import select

from app.agents.post_meeting.state import (
    PostMeetingRuntimeContext,
    PostMeetingState,
)
from app.database.models.meeting import Meeting, MeetingAttendee
from app.database.models.user import User
from app.repositories.transcript_repository import (
    claim_transcript_for_processing,
    get_transcript_by_id,
    mark_transcript_failed,
    save_meeting_intelligence,
)
from app.schemas.transcript import MeetingIntelligenceExtraction
from app.services.meeting_intelligence_service import (
    extract_meeting_intelligence,
)
from app.services.embedding_service import (
    generate_transcript_embeddings,
)

logger = logging.getLogger(__name__)


async def load_transcript_node(
    state: PostMeetingState,
    runtime: Runtime[PostMeetingRuntimeContext],
) -> dict:
    """
    Load a transcript and its meeting context.

    Manual processing claims the transcript here.
    Background workers can pass an already-claimed transcript.
    """

    db = runtime.context.db
    transcript_id = UUID(state["transcript_id"])
    claimed = False

    try:
        already_claimed = state.get("already_claimed", False)

        # 1. Claim the transcript or validate the worker's claim.
        if already_claimed:
            transcript = await get_transcript_by_id(
                db=db,
                transcript_id=transcript_id,
            )

            if transcript is None:
                return {
                    "processing_status": "failed",
                    "error_message": "Transcript not found.",
                }

            if transcript.processing_status != "processing":
                return {
                    "meeting_id": (
                        str(transcript.meeting_id)
                        if transcript.meeting_id
                        else None
                    ),
                    "processing_status": "skipped",
                    "error_message": (
                        "Transcript is no longer in processing status."
                    ),
                }

            claimed = True

        else:
            transcript = await claim_transcript_for_processing(
                db=db,
                transcript_id=transcript_id,
            )

            if transcript is None:
                existing = await get_transcript_by_id(
                    db=db,
                    transcript_id=transcript_id,
                )

                if existing is None:
                    return {
                        "processing_status": "failed",
                        "error_message": "Transcript not found.",
                    }

                return {
                    "meeting_id": (
                        str(existing.meeting_id)
                        if existing.meeting_id
                        else None
                    ),
                    "processing_status": "skipped",
                    "error_message": (
                        "Transcript cannot be claimed. "
                        f"Current status: {existing.processing_status}."
                    ),
                }

            claimed = True

        if transcript.meeting_id is None:
            raise ValueError(
                "Transcript is not associated with a meeting."
            )

        # 2. Retrieve the associated meeting.
        meeting = await db.get(
            Meeting,
            transcript.meeting_id,
        )

        if meeting is None:
            raise LookupError("Associated meeting was not found.")

        # 3. Prepare the graph state.
        started_at = transcript.started_at or meeting.start_at

        transcript_id_value = str(transcript.id)
        meeting_id_value = str(meeting.id)
        transcript_text = transcript.raw_transcript
        meeting_title = meeting.title
        timezone = meeting.timezone or "Asia/Dhaka"

        # Close the database transaction before external API calls.
        await db.commit()

        return {
            "transcript_id": transcript_id_value,
            "meeting_id": meeting_id_value,
            "transcript_text": transcript_text,
            "meeting_title": meeting_title,
            "meeting_started_at": (
                started_at.isoformat() if started_at else None
            ),
            "timezone": timezone,
            "processing_status": "processing",
            "error_message": None,
        }

    except Exception:
        logger.exception(
            "Unable to load transcript %s",
            transcript_id,
        )

        if claimed:
            try:
                await db.rollback()

                await mark_transcript_failed(
                    db=db,
                    transcript_id=transcript_id,
                    error_message=(
                        "Unable to load transcript for processing."
                    ),
                )

            except Exception:
                logger.exception(
                    "Unable to mark transcript %s as failed",
                    transcript_id,
                )

        return {
            "processing_status": "failed",
            "error_message": "Unable to load transcript for processing.",
        }

async def extract_intelligence_node(
    state: PostMeetingState,
    runtime: Runtime[PostMeetingRuntimeContext],
) -> dict:
    """
    Generate meeting summaries, decisions and action items.
    """

    try:
        started_at = (
            datetime.fromisoformat(state["meeting_started_at"])
            if state.get("meeting_started_at")
            else None
        )

        db = runtime.context.db
        meeting_id = UUID(state["meeting_id"])
        meeting = await db.get(Meeting, meeting_id)

        participants: list[dict[str, str | None]] = []

        if meeting is not None:
            organizer = await db.get(User, meeting.owner_id)
            if organizer is not None:
                participants.append({
                    "display_name": organizer.display_name,
                    "email": organizer.email,
                })

            attendee_result = await db.scalars(
                select(MeetingAttendee).where(
                    MeetingAttendee.meeting_id == meeting_id
                )
            )

            for attendee in attendee_result.all():
                participants.append({
                    "display_name": attendee.display_name,
                    "email": attendee.email,
                })

        intelligence = await extract_meeting_intelligence(
            transcript_text=state["transcript_text"],
            meeting_title=state["meeting_title"],
            meeting_started_at=started_at,
            timezone=state.get("timezone", "Asia/Dhaka"),
            participants=participants,
        )

        return {
            "intelligence": intelligence.model_dump(mode="json"),
            "summary_generated": bool(intelligence.summary),
            "decisions_count": len(intelligence.decisions),
            "action_items_count": len(intelligence.action_items),
            "processing_status": "processing",
            "error_message": None,
        }

    except Exception:
        logger.exception(
            "Intelligence extraction failed for transcript %s",
            state.get("transcript_id"),
        )

        return {
            "processing_status": "failed",
            "error_message": "Meeting intelligence extraction failed.",
        }


async def generate_embeddings_node(
    state: PostMeetingState,
    runtime: Runtime[PostMeetingRuntimeContext],
) -> dict:
    """
    Generate searchable chunks and embeddings
    for the complete meeting transcript.
    """

    try:
        chunks = await generate_transcript_embeddings(state["transcript_text"])

        if not chunks:
            raise ValueError("No transcript chunks were generated.")

        return {
            "chunks": chunks,
            "processing_status": "processing",
            "error_message": None,
        }

    except Exception:
        logger.exception(
            "Embedding generation failed for transcript %s",
            state.get("transcript_id"),
        )

        return {
            "processing_status": "failed",
            "error_message": "Transcript embedding generation failed.",
        }


async def persist_intelligence_node(
    state: PostMeetingState,
    runtime: Runtime[PostMeetingRuntimeContext],
) -> dict:
    """
    Persist extracted intelligence and complete processing.
    """

    db = runtime.context.db
    transcript_id = UUID(state["transcript_id"])

    try:
        intelligence = MeetingIntelligenceExtraction.model_validate(
            state["intelligence"]
        )

        chunks = state.get("chunks")

        if chunks is None:
            raise ValueError("Transcript embeddings are missing.")

        await save_meeting_intelligence(
            db=db,
            transcript_id=transcript_id,
            intelligence=intelligence,
            chunks=chunks,
        )

        logger.info(
            "Post-meeting intelligence persisted: transcript_id=%s",
            transcript_id,
        )

        return {
            "processing_status": "completed",
            "error_message": None,
        }

    except Exception:
        logger.exception(
            "Intelligence persistence failed for transcript %s",
            transcript_id,
        )

        try:
            await db.rollback()

            await mark_transcript_failed(
                db=db,
                transcript_id=transcript_id,
            )

        except Exception:
            logger.exception(
                "Unable to mark transcript %s as failed",
                transcript_id,
            )

        return {
            "processing_status": "failed",
            "error_message": "Unable to persist meeting intelligence.",
        }
