from datetime import datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

MeetingStatus = Literal["scheduled", "cancelled", "completed"]

RSVPStatus = Literal[
    "needsAction",
    "accepted",
    "declined",
    "tentative",
]


def _validate_aware_datetime(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Datetime must include timezone information.")
    return value


def _validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("Timezone must be a valid IANA timezone.") from exc

    return value


class MeetingUpdateRequest(BaseModel):
    title: str | None = Field(
        default=None,
        min_length=1,
        max_length=250,
    )
    description: str | None = None
    start_at: datetime | None = None
    end_at: datetime | None = None
    timezone: str | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Meeting title cannot be empty.")
        return value

    @field_validator("start_at", "end_at")
    @classmethod
    def validate_datetimes(cls, value):
        if value is not None:
            return _validate_aware_datetime(value)
        return value

    @field_validator("timezone")
    @classmethod
    def validate_timezone_field(cls, value):
        if value is not None:
            return _validate_timezone(value)
        return value

    @model_validator(mode="after")
    def validate_update(self):
        for field in ("title", "start_at", "end_at", "timezone"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null.")

        if (
            self.start_at is not None
            and self.end_at is not None
            and self.end_at <= self.start_at
        ):
            raise ValueError("Meeting end time must be after start time.")

        return self


class MeetingAttendeeResponse(BaseModel):
    display_name: str | None = None
    email: EmailStr
    rsvp_status: RSVPStatus


class MeetingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    description: str | None

    start_at: datetime
    end_at: datetime
    timezone: str

    google_event_id: str | None
    google_meet_url: str | None

    status: MeetingStatus
    created_at: datetime

    attendees: list[MeetingAttendeeResponse] = Field(default_factory=list)


class MeetingListResponse(BaseModel):
    items: list[MeetingResponse]
    total: int
    limit: int
    offset: int
