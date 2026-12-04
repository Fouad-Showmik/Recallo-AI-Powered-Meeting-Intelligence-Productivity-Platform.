from uuid import UUID

from pydantic import BaseModel, EmailStr


class AuthUserResponse(BaseModel):
    id: UUID
    email: EmailStr
    display_name: str | None
    timezone: str
    calendar_connected: bool
