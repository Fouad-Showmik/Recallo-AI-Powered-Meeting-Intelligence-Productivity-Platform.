from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.participant import ParticipantResponse


class ParticipantGroupCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Group name cannot be empty.")
        return value


class ParticipantGroupUpdateRequest(ParticipantGroupCreateRequest):
    pass


class ParticipantGroupMembersUpdateRequest(BaseModel):
    participant_ids: list[UUID] = Field(default_factory=list, max_length=500)


class ParticipantGroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    created_at: datetime
    participants: list[ParticipantResponse] = Field(default_factory=list)
    member_count: int = 0
