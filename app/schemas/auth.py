from uuid import UUID

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator


class AuthUserResponse(BaseModel):
    id: UUID
    email: EmailStr
    display_name: str | None
    timezone: str
    calendar_connected: bool


class AuthUserUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, max_length=150)
    timezone: str | None = Field(default=None, min_length=1, max_length=60)

    @field_validator("display_name")
    @classmethod
    def normalize_display_name(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Timezone must be a valid IANA timezone.") from exc
        return value

    @model_validator(mode="after")
    def require_update(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update.")
        if "timezone" in self.model_fields_set and self.timezone is None:
            raise ValueError("Timezone cannot be null.")
        return self
