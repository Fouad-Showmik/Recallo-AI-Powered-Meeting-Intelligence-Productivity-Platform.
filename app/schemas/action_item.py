from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

ActionItemStatus = Literal["open", "in_progress", "completed", "cancelled"]


class ActionItemUpdateRequest(BaseModel):
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    assignee_name: str | None = Field(default=None, max_length=150)
    assignee_email: EmailStr | None = None
    due_date: date | None = None
    status: ActionItemStatus | None = None

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Action item description cannot be empty.")
        return value

    @field_validator("assignee_name")
    @classmethod
    def normalize_assignee_name(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class ActionItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    meeting_id: UUID
    meeting_title: str
    description: str
    assignee_name: str | None
    assignee_email: str | None
    due_date: date | None
    status: str
    confidence: float | None
    created_at: datetime


class ActionItemListResponse(BaseModel):
    items: list[ActionItemResponse]
    total: int
    limit: int
    offset: int
