import logging
from uuid import UUID
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.post_meeting.graph import build_post_meeting_graph
from app.agents.post_meeting.state import PostMeetingRuntimeContext

logger = logging.getLogger(__name__)


async def process_transcript(
    db: AsyncSession,
    transcript_id: UUID,
    already_claimed: bool = False,
) -> dict[str, Any]:
    """
    Execute Recallo's post-meeting intelligence workflow.

    LangGraph coordinates:
    1. Transcript loading and claiming.
    2. Meeting intelligence extraction.
    3. Transcript embedding generation.
    4. Intelligence and embedding persistence.

    Returns a compact processing result.
    """

    graph = build_post_meeting_graph()

    runtime_context = PostMeetingRuntimeContext(
        db=db,
    )

    try:
        final_state = await graph.ainvoke(
            {
                "transcript_id": str(transcript_id),
                "already_claimed": already_claimed,
            },
            context=runtime_context,
        )

        processing_status = final_state.get(
            "processing_status",
            "failed",
        )

        result = {
            "status": processing_status,
            "transcript_id": str(transcript_id),
            "meeting_id": final_state.get("meeting_id"),
            "summary_generated": final_state.get(
                "summary_generated",
                False,
            ),
            "decisions_count": final_state.get(
                "decisions_count",
                0,
            ),
            "action_items_count": final_state.get(
                "action_items_count",
                0,
            ),
            "error_message": final_state.get("error_message"),
        }

        logger.info(
            "Post-meeting workflow finished: transcript_id=%s status=%s",
            transcript_id,
            processing_status,
        )

        return result

    except Exception:
        logger.exception(
            "Post-meeting workflow execution failed: transcript_id=%s",
            transcript_id,
        )
        raise
