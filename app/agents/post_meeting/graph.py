import logging
from typing import Literal

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime

from app.agents.post_meeting.state import (
    PostMeetingInputState,
    PostMeetingRuntimeContext,
    PostMeetingState,
)
from app.agents.post_meeting.nodes import (
    load_transcript_node,
    extract_intelligence_node,
    generate_embeddings_node,
    persist_intelligence_node,
)
from app.repositories.transcript_repository import (
    mark_transcript_failed,
)

from uuid import UUID

logger = logging.getLogger(__name__)


async def mark_processing_failed_node(
    state: PostMeetingState,
    runtime: Runtime[PostMeetingRuntimeContext],
) -> dict:
    """Mark a failed transcript processing attempt."""

    transcript_id = UUID(state["transcript_id"])

    try:
        await runtime.context.db.rollback()

        await mark_transcript_failed(
            db=runtime.context.db,
            transcript_id=transcript_id,
            error_message=(
                state.get("error_message")
                or "Post-meeting processing failed."
            ),
        )

    except Exception:
        logger.exception(
            "Failed to update transcript status: %s",
            transcript_id,
        )

    return {
        "processing_status": "failed",
        "error_message": (
            state.get("error_message") or "Post-meeting processing failed."
        ),
    }


def route_after_load(
    state: PostMeetingState,
) -> Literal["extract_intelligence", "end"]:

    if state.get("processing_status") == "processing":
        return "extract_intelligence"

    return "end"


def route_after_extraction(
    state: PostMeetingState,
) -> Literal["generate_embeddings", "mark_failed", "end"]:

    if (
        state.get("processing_status") == "processing"
        and state.get("intelligence") is not None
    ):
        return "generate_embeddings"

    if state.get("processing_status") == "failed":
        return "mark_failed"

    return "end"


def route_after_embeddings(
    state: PostMeetingState,
) -> Literal["persist_intelligence", "mark_failed", "end"]:

    if (
        state.get("processing_status") == "processing"
        and state.get("chunks") is not None
    ):
        return "persist_intelligence"

    if state.get("processing_status") == "failed":
        return "mark_failed"

    return "end"


def build_post_meeting_graph():
    """Build Recallo's post-meeting intelligence workflow."""

    builder = StateGraph(
        state_schema=PostMeetingState,
        input_schema=PostMeetingInputState,
        context_schema=PostMeetingRuntimeContext,
    )

    builder.add_node(
        "load_transcript",
        load_transcript_node,
    )

    builder.add_node(
        "extract_intelligence",
        extract_intelligence_node,
    )

    builder.add_node(
        "generate_embeddings",
        generate_embeddings_node,
    )

    builder.add_node(
        "persist_intelligence",
        persist_intelligence_node,
    )

    builder.add_node(
        "mark_failed",
        mark_processing_failed_node,
    )

    builder.add_edge(START, "load_transcript")

    builder.add_conditional_edges(
        "load_transcript",
        route_after_load,
        {
            "extract_intelligence": "extract_intelligence",
            "end": END,
        },
    )

    builder.add_conditional_edges(
        "extract_intelligence",
        route_after_extraction,
        {
            "generate_embeddings": "generate_embeddings",
            "mark_failed": "mark_failed",
            "end": END,
        },
    )

    builder.add_conditional_edges(
        "generate_embeddings",
        route_after_embeddings,
        {
            "persist_intelligence": "persist_intelligence",
            "mark_failed": "mark_failed",
            "end": END,
        },
    )

    builder.add_edge("persist_intelligence", END)
    builder.add_edge("mark_failed", END)

    return builder.compile()
