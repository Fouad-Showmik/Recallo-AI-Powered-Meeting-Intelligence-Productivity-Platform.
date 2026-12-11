from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)


class ParticipantResolveRequest(BaseModel):
    display_name: str | None = Field(
        default=None,
        max_length=150,
    )

    email: EmailStr | None = None

    @model_validator(mode="after")
    def validate_input(self):
        if not self.display_name and not self.email:
            raise ValueError(
                "Participant name or email is required."
            )

        return self


class ParticipantConfirmRequest(BaseModel):
    display_name: str = Field(
        min_length=1,
        max_length=150,
    )

    email: EmailStr

    source: Literal[
        "user_provided",
        "calendar_history",
    ] = "user_provided"


class ParticipantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str
    email: EmailStr
    source: str


class ParticipantGroupCandidate(BaseModel):
    id: UUID
    name: str


class ParticipantCandidate(BaseModel):
    display_name: str
    email: EmailStr
    last_seen_at: datetime | None = None


class ParticipantResolutionResponse(BaseModel):
    status: Literal[
        "found",
        "group_found",
        "ambiguous",
        "confirmation_required",
        "email_required",
    ]

    source: str | None = None

    participant: ParticipantResponse | None = None
    group: ParticipantGroupCandidate | None = None
    participants: list[ParticipantResponse] = Field(default_factory=list)

    candidate: ParticipantCandidate | None = None

    candidates: list[ParticipantCandidate] = Field(
        default_factory=list
    )

    message: str | None = None

class ParticipantDirectoryItem(ParticipantResponse):
    created_at: datetime
    meeting_count: int = 0


class ParticipantDirectoryResponse(BaseModel):
    items: list[ParticipantDirectoryItem]
    total: int
    limit: int
    offset: int


class ParticipantUpdateRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=150)

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Participant name cannot be empty.")
        return value
