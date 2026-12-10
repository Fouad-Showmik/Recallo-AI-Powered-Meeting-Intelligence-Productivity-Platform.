from datetime import datetime
from typing import Any, Literal

from pydantic import (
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
    model_config = ConfigDict(extra="ignore")

    webhook_body_type: Literal["simple", "advanced"] | None = None

    meeting_software: str
    meeting_title: str

    meeting_start_timestamp: str
    meeting_end_timestamp: str

    transcript: str | list[dict[str, Any]]

    chat_messages: str | list[dict[str, Any]] | None = None

    # Optional compatibility fields for other webhook versions.
    provider_transcript_id: str | None = None
    google_event_id: str | None = None
    google_meet_url: str | None = None

    @model_validator(mode="before")
    @classmethod
    def normalize_field_names(cls, values):
        if not isinstance(values, dict):
            return values

        values = dict(values)

        aliases = {
            "webhook_body_type": "webhookBodyType",
            "meeting_software": "meetingSoftware",
            "meeting_title": "meetingTitle",
            "meeting_start_timestamp": "meetingStartTimestamp",
            "meeting_end_timestamp": "meetingEndTimestamp",
            "chat_messages": "chatMessages",
            "provider_transcript_id": "providerTranscriptId",
            "google_event_id": "googleEventId",
            "google_meet_url": "googleMeetUrl",
        }

        for field, alias in aliases.items():
            if field not in values and alias in values:
                values[field] = values[alias]

        # Compatibility with Recallo's older internal payload.
        legacy_aliases = {
            "meeting_software": "meeting_platform",
            "meeting_start_timestamp": "started_at",
            "meeting_end_timestamp": "ended_at",
            "transcript": "transcript_text",
        }

        for field, legacy_field in legacy_aliases.items():
            if field not in values and legacy_field in values:
                values[field] = values[legacy_field]

        return values

    def to_transcript_text(self) -> str:
        """Convert simple and advanced transcripts into plain text."""

        if isinstance(self.transcript, str):
            return self.transcript.strip()

        lines = []

        for segment in self.transcript:
            speaker = segment.get("personName") or "Unknown speaker"
            timestamp = segment.get("timestamp")
            content = segment.get("transcriptText") or ""

            if timestamp:
                lines.append(
                    f"{speaker} ({timestamp})\n{content}"
                )
            else:
                lines.append(
                    f"{speaker}\n{content}"
                )

        return "\n\n".join(lines)

    def to_chat_message_records(self) -> list[dict[str, Any]]:
        """Normalize simple and advanced chat messages."""

        if not self.chat_messages:
            return []

        if isinstance(self.chat_messages, str):
            return [
                {
                    "speaker": "Meeting chat",
                    "timestamp": None,
                    "text": self.chat_messages.strip(),
                }
            ]

        return [
            {
                "speaker": item.get("personName") or "Unknown",
                "timestamp": item.get("timestamp"),
                "text": item.get("chatMessageText") or "",
            }
            for item in self.chat_messages
        ]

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

class WebhookConfigurationStatus(BaseModel):
    configured: bool
    endpoint_path: str
    authentication: str