import asyncio
from datetime import datetime
from typing import Any
from uuid import uuid4

from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.config import settings
from app.core.security import decrypt_secret
from app.database.models.user import User

GOOGLE_CALENDAR_SCOPES = [
    "https://www.googleapis.com/auth/calendar.freebusy",
    "https://www.googleapis.com/auth/calendar.events",
]


# Raised when a Google Calendar operation fails.
class GoogleCalendarError(Exception):
    pass


# Client for communicating with Google Calendar API.
class GoogleCalendarClient:

    # Build an authenticated Google Calendar service.
    @staticmethod
    def _build_service(
        refresh_token: str,
    ):

        client_secret = settings.google_client_secret.get_secret_value()

        if not settings.google_client_id or not client_secret:
            raise RuntimeError("Google OAuth credentials are not configured.")

        credentials = Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=settings.google_client_id,
            client_secret=client_secret,
            scopes=GOOGLE_CALENDAR_SCOPES,
        )

        return build(
            "calendar",
            "v3",
            credentials=credentials,
            cache_discovery=False,
        )

    # Retrieve and decrypt the user's Google refresh token.
    @staticmethod
    def _get_refresh_token(user: User):

        if not user.google_refresh_token_encrypted:
            raise GoogleCalendarError(
                "Google Calendar is not connected. "
                "Please reconnect your Google account."
            )

        try:
            return decrypt_secret(user.google_refresh_token_encrypted)
        except ValueError as exc:
            raise GoogleCalendarError("Unable to decrypt Google credentials.") from exc

    # Execute a synchronous Google API request
    # without blocking the FastAPI event loop.
    async def _run_google_request(
        self,
        user: User,
        operation,
    ):

        refresh_token = self._get_refresh_token(user)

        def execute():
            service = self._build_service(refresh_token)
            return operation(service)

        try:
            return await asyncio.to_thread(execute)

        except RefreshError as exc:
            raise GoogleCalendarError(
                "Google credentials could not be refreshed. "
                "Please reconnect your Google account."
            ) from exc

        except HttpError as exc:
            status_code = getattr(
                exc.resp,
                "status",
                "unknown",
            )

            raise GoogleCalendarError(
                f"Google Calendar API request failed: " f"HTTP {status_code}."
            ) from exc

    @staticmethod
    def _validate_time_range(
        start_at: datetime,
        end_at: datetime,
    ):
        if (
            start_at.tzinfo is None
            or start_at.utcoffset() is None
            or end_at.tzinfo is None
            or end_at.utcoffset() is None
        ):
            raise ValueError("Start and end times must include timezone information.")

        if end_at <= start_at:
            raise ValueError("Meeting end time must be after start time.")

    # Retrieve busy periods from the requesting user's
    # primary Google Calendar.
    async def get_primary_free_busy(
        self,
        user: User,
        start_at: datetime,
        end_at: datetime,
        timezone: str,
    ):

        self._validate_time_range(start_at, end_at)

        def request(service):
            response = (
                service.freebusy()
                .query(
                    body={
                        "timeMin": start_at.isoformat(),
                        "timeMax": end_at.isoformat(),
                        "timeZone": timezone,
                        "items": [{"id": "primary"}],
                    }
                )
                .execute()
            )

            calendar = response.get("calendars", {}).get("primary", {})

            errors = calendar.get("errors", [])

            if errors:
                raise GoogleCalendarError(
                    f"Unable to retrieve calendar availability: " f"{errors}"
                )

            return calendar.get("busy", [])

        return await self._run_google_request(
            user,
            request,
        )

    # Create a Google Calendar event with a Google Meet
    # conference request and invite participants.

    async def create_meeting_event(
        self,
        user: User,
        title: str,
        start_at: datetime,
        end_at: datetime,
        timezone: str,
        attendees: list[dict[str, str]],
        description: str | None = None,
    ):

        self._validate_time_range(start_at, end_at)

        if not title.strip():
            raise ValueError("Meeting title cannot be empty.")

        attendee_list = [
            {
                "email": attendee["email"].strip().lower(),
                **(
                    {"displayName": attendee["display_name"]}
                    if attendee.get("display_name")
                    else {}
                ),
            }
            for attendee in attendees
        ]

        event_body = {
            "summary": title,
            "description": description,
            "start": {
                "dateTime": start_at.isoformat(),
                "timeZone": timezone,
            },
            "end": {
                "dateTime": end_at.isoformat(),
                "timeZone": timezone,
            },
            "attendees": attendee_list,
            "conferenceData": {
                "createRequest": {
                    "requestId": str(uuid4()),
                    "conferenceSolutionKey": {"type": "hangoutsMeet"},
                }
            },
        }

        def request(service):
            return (
                service.events()
                .insert(
                    calendarId="primary",
                    body=event_body,
                    conferenceDataVersion=1,
                    sendUpdates="all",
                )
                .execute()
            )

        return await self._run_google_request(
            user,
            request,
        )

    # Retrieve a specific Google Calendar event.
    async def get_event(
        self,
        user: User,
        event_id: str,
    ):

        def request(service):
            return (
                service.events()
                .get(
                    calendarId="primary",
                    eventId=event_id,
                )
                .execute()
            )

        return await self._run_google_request(
            user,
            request,
        )

    # Update an existing Google Calendar event.
    async def update_event(
        self,
        user: User,
        event_id: str,
        updates: dict[str, Any],
    ):

        def request(service):
            return (
                service.events()
                .patch(
                    calendarId="primary",
                    eventId=event_id,
                    body=updates,
                    sendUpdates="all",
                    conferenceDataVersion=1,
                )
                .execute()
            )

        return await self._run_google_request(
            user,
            request,
        )

    # Cancel an existing Google Calendar event.
    async def delete_event(
        self,
        user: User,
        event_id: str,
    ):

        def request(service):
            return (
                service.events()
                .delete(
                    calendarId="primary",
                    eventId=event_id,
                    sendUpdates="all",
                )
                .execute()
            )

        await self._run_google_request(
            user,
            request,
        )
