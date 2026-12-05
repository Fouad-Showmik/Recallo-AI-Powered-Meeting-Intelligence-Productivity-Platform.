from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class AgentChatRequest(BaseModel):
    message: str = Field(
        min_length=1,
        max_length=12000,
    )

    # Omit when starting a new conversation.
    thread_id: UUID | None = None


class AgentApprovalRequest(BaseModel):
    thread_id: UUID
    approved: bool


class AgentWorkflowResponse(BaseModel):
    thread_id: UUID

    intent: str | None = None
    workflow_status: str

    response_text: str | None = None

    approval_required: bool = False
    approval_request: dict[str, Any] | None = None

    available_slots: list[dict[str, Any]] = Field(default_factory=list)

    resolved_participants: list[dict[str, Any]] = Field(default_factory=list)

    unresolved_participants: list[str] = Field(default_factory=list)

    created_meeting: dict[str, Any] | None = None

    error_code: str | None = None
