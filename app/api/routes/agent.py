import logging
from uuid import UUID, uuid4
from typing import Any

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)

from langchain_core.messages import HumanMessage
from langgraph.types import Command

from app.api.dependencies import get_current_user
from app.agents.checkpointer import recallo_graph_context
from app.agents.state import RecalloRuntimeContext
from app.database.models.user import User
from app.schemas.agent import (
    AgentChatRequest,
    AgentApprovalRequest,
    AgentWorkflowResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/agent",
    tags=["AI Agent"],
)


# Only currently implemented approval actions are allowed.
ALLOWED_APPROVAL_ACTIONS = {
    "confirm_participant",
    "create_meeting_event",
}


def build_thread_config(
    user_id: UUID,
    thread_id: UUID,
) -> dict:
    """
    Namespace thread IDs by authenticated user.

    This prevents one user from accessing another
    user's LangGraph checkpoint.
    """

    internal_thread_id = f"{user_id}:{thread_id}"

    return {
        "configurable": {
            "thread_id": internal_thread_id,
        }
    }


def build_runtime_context(
    current_user: User,
    approved_actions: frozenset[str] = frozenset(),
) -> RecalloRuntimeContext:

    return RecalloRuntimeContext(
        user_id=current_user.id,
        timezone=current_user.timezone or "Asia/Dhaka",
        request_id=str(uuid4()),
        approved_actions=approved_actions,
    )


def build_workflow_response(
    thread_id: UUID,
    state: dict[str, Any],
) -> AgentWorkflowResponse:

    workflow_status = state.get(
        "workflow_status",
        "unknown",
    )

    return AgentWorkflowResponse(
        thread_id=thread_id,
        intent=state.get("intent"),
        workflow_status=workflow_status,
        response_text=state.get("response_text"),
        approval_required=(workflow_status == "awaiting_approval"),
        approval_request=state.get("approval_request"),
        available_slots=state.get("available_slots") or [],
        resolved_participants=(state.get("resolved_participants") or []),
        unresolved_participants=(state.get("unresolved_participants") or []),
        created_meeting=state.get("created_meeting"),
        error_code=state.get("error_code"),
    )


@router.post(
    "/chat",
    response_model=AgentWorkflowResponse,
)
async def chat_with_agent(
    payload: AgentChatRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Start or continue a Recallo AI conversation.
    """

    # Generate an ID for a new conversation.
    thread_id = payload.thread_id or uuid4()

    config = build_thread_config(
        user_id=current_user.id,
        thread_id=thread_id,
    )

    runtime_context = build_runtime_context(
        current_user=current_user,
    )

    try:
        async with recallo_graph_context() as graph:

            # Check whether this conversation has a pending approval.
            snapshot = await graph.aget_state(config)

            if (
                snapshot.values
                and snapshot.values.get("workflow_status") == "awaiting_approval"
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=(
                        "This conversation has a pending approval. "
                        "Approve or reject it before sending another message."
                    ),
                )

            # Execute or continue the conversation.
            await graph.ainvoke(
                {"messages": [HumanMessage(content=payload.message)]},
                config=config,
                context=runtime_context,
            )

            # Retrieve the latest persisted state.
            snapshot = await graph.aget_state(config)

            state = snapshot.values or {}

            return build_workflow_response(
                thread_id=thread_id,
                state=state,
            )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "LangGraph chat execution failed for user %s",
            current_user.id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process your message.",
        )


@router.post(
    "/approval",
    response_model=AgentWorkflowResponse,
)
async def handle_agent_approval(
    payload: AgentApprovalRequest,
    current_user: User = Depends(get_current_user),
):
    """
    Approve or reject a pending LangGraph action
    and resume the existing workflow.
    """

    config = build_thread_config(
        user_id=current_user.id,
        thread_id=payload.thread_id,
    )

    try:
        async with recallo_graph_context() as graph:

            # Retrieve the pending workflow.
            snapshot = await graph.aget_state(config)

            if not snapshot.values:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Conversation not found.",
                )

            # Verify that this graph is actually waiting
            # for an approval interruption.
            if snapshot.values.get(
                "workflow_status"
            ) != "awaiting_approval" or snapshot.next != ("request_approval",):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="No pending approval was found.",
                )

            approval_request = snapshot.values.get("approval_request")

            if not approval_request:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Pending approval information is missing.",
                )

            # Derive the action from PostgreSQL checkpoint state.
            # Never accept an action name from the frontend.
            action = approval_request.get("action")

            if action not in ALLOWED_APPROVAL_ACTIONS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Unsupported approval action.",
                )

            # Issue a trusted runtime grant only after
            # an explicit approval from the authenticated user.
            approved_actions = frozenset({action}) if payload.approved else frozenset()

            runtime_context = build_runtime_context(
                current_user=current_user,
                approved_actions=approved_actions,
            )

            # Resume the interrupted LangGraph workflow.
            await graph.ainvoke(
                Command(resume={"approved": payload.approved}),
                config=config,
                context=runtime_context,
            )

            # Get the updated graph state.
            updated_snapshot = await graph.aget_state(config)

            state = updated_snapshot.values or {}

            return build_workflow_response(
                thread_id=payload.thread_id,
                state=state,
            )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Approval processing failed for user %s",
            current_user.id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process the approval request.",
        )

@router.get(
    "/{thread_id}",
    response_model=AgentWorkflowResponse,
)
async def get_agent_thread(
    thread_id: UUID,
    current_user: User = Depends(get_current_user),
):
    """Restore the latest state of an authenticated conversation."""

    config = build_thread_config(
        user_id=current_user.id,
        thread_id=thread_id,
    )

    try:
        async with recallo_graph_context() as graph:
            snapshot = await graph.aget_state(config)

            if not snapshot.values:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Conversation not found.",
                )

            return build_workflow_response(
                thread_id=thread_id,
                state=snapshot.values,
            )

    except HTTPException:
        raise

    except Exception:
        logger.exception(
            "Unable to restore agent thread for user %s",
            current_user.id,
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to restore this conversation.",
        )