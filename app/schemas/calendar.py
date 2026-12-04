from datetime import datetime
from pydantic import (
    BaseModel,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)
from typing import Literal


class AvailabilityRequest(BaseModel):
    start_at: datetime
    end_at: datetime

    timezone: str = "Asia/Dhaka"

    meeting_duration_minutes: int = Field(
        default=30,
        ge=15,
        le=480,
    )

    slot_interval_minutes: int = Field(
        default=15,
        ge=5,
        le=120,
    )

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.start_at.tzinfo is None or self.end_at.tzinfo is None:
            raise ValueError("Start and end times must include timezone information.")

        if self.end_at <= self.start_at:
            raise ValueError("End time must be after start time.")

        return self


class AvailableSlot(BaseModel):
    start_at: datetime
    end_at: datetime
    timezone: str


class AvailabilityResponse(BaseModel):
    timezone: str
    slots: list[AvailableSlot]


class MeetingAttendeeInput(BaseModel):
    display_name: str | None = Field(
        default=None,
        max_length=150,
    )

    email: EmailStr


class CreateMeetingRequest(BaseModel):
    title: str = Field(
        min_length=1,
        max_length=250,
    )

    description: str | None = None

    start_at: datetime
    end_at: datetime

    timezone: str = "Asia/Dhaka"

    attendees: list[MeetingAttendeeInput] = Field(default_factory=list)

    user_approved: bool = False

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Meeting title cannot be empty.")

        return value

    @model_validator(mode="after")
    def validate_time_range(self):
        if self.start_at.tzinfo is None or self.end_at.tzinfo is None:
            raise ValueError("Meeting times must include timezone information.")

        if self.end_at <= self.start_at:
            raise ValueError("Meeting end time must be after start time.")

        return self


class MeetingEventResponse(BaseModel):
    meeting_id: str
    event_id: str
    title: str
    status: str
    html_link: str | None = None
    google_meet_url: str | None = None
    conference_status: str | None = None


class AttendeeRSVPResponse(BaseModel):
    display_name: str | None = None
    email: EmailStr
    rsvp_status: Literal[
        "needsAction",
        "accepted",
        "declined",
        "tentative",
    ]


class RSVPSyncResponse(BaseModel):
    meeting_id: str
    event_id: str
    title: str
    attendee_count: int
    updated_count: int
    attendees_omitted: bool = False
    attendees: list[AttendeeRSVPResponse]
