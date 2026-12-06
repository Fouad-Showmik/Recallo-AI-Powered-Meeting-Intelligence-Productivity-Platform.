from datetime import datetime
from typing import Any

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class TranscriptChatMessage(BaseModel):

    model_config = ConfigDict(extra="forbid")

    speaker: str = Field(
        min_length=1,
        max_length=150,
    )

    text: str = Field(
        min_length=1,
        max_length=5000,
    )

    timestamp: datetime | None = None


class TranscriptCompletedWebhook(BaseModel):

    model_config = ConfigDict(extra="forbid")

    provider_transcript_id: str = Field(
        min_length=1,
        max_length=255,
    )

    meeting_title: str = Field(
        min_length=1,
        max_length=250,
    )

    meeting_platform: str = Field(
        default="google_meet",
        min_length=2,
        max_length=50,
    )

    google_meet_url: AnyHttpUrl | None = None

    google_event_id: str | None = Field(
        default=None,
        max_length=255,
    )

    started_at: datetime | None = None

    ended_at: datetime | None = None

    transcript_text: str = Field(
        min_length=1,
        max_length=1_500_000,
    )

    chat_messages: list[TranscriptChatMessage] = Field(
        default_factory=list,
        max_length=2000,
    )

    @field_validator("provider_transcript_id")
    @classmethod
    def validate_provider_id(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("Provider transcript ID cannot be empty.")

        return value

    @field_validator("google_event_id")
    @classmethod
    def validate_event_id(
        cls,
        value: str | None,
    ) -> str | None:

        if value is None:
            return None

        value = value.strip()

        return value or None

    @model_validator(mode="after")
    def validate_meeting_reference(self):

        if not self.google_event_id and not self.google_meet_url:
            raise ValueError("Provide either google_event_id or google_meet_url.")

        for field_name in (
            "started_at",
            "ended_at",
        ):
            value = getattr(self, field_name)

            if value is not None:
                if value.tzinfo is None or value.utcoffset() is None:
                    raise ValueError(f"{field_name} must include a timezone.")

        if self.started_at and self.ended_at and self.ended_at <= self.started_at:
            raise ValueError("ended_at must be later than started_at.")

        if self.google_meet_url:

            url = self.google_meet_url

            if url.scheme != "https" or url.host.lower() != "meet.google.com":
                raise ValueError("google_meet_url must be a valid Google Meet URL.")

        return self


class WebhookSecretResponse(BaseModel):

    secret: str

    message: str


class TranscriptIngestionResponse(BaseModel):

    status: str

    transcript_record_id: str

    provider_transcript_id: str

    duplicate: bool

    meeting_matched: bool

    meeting_id: str | None = None

    processing_status: str
