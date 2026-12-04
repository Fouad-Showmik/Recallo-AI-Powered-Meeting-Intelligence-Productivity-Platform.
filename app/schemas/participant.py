from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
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


class ParticipantCandidate(BaseModel):
    display_name: str
    email: EmailStr
    last_seen_at: datetime | None = None


class ParticipantResolutionResponse(BaseModel):
    status: Literal[
        "found",
        "ambiguous",
        "confirmation_required",
        "email_required",
    ]

    source: str | None = None

    participant: ParticipantResponse | None = None

    candidate: ParticipantCandidate | None = None

    candidates: list[ParticipantCandidate] = Field(
        default_factory=list
    )

    message: str | None = None