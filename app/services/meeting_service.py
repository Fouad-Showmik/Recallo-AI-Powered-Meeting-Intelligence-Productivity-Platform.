from datetime import datetime, timezone
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.google.calendar_client import GoogleCalendarClient
from app.database.models.meeting import Meeting, MeetingAttendee
from app.database.models.user import User
from app.repositories import meeting_repository
from app.schemas.meeting import MeetingUpdateRequest


class MeetingService:

    def __init__(self):
        self.calendar_client = GoogleCalendarClient()

    @staticmethod
    async def _complete_elapsed_meetings(
        db: AsyncSession,
        owner_id: UUID,
    ) -> None:
        """Mark scheduled meetings as completed after their end time."""

        result = await db.execute(
            update(Meeting)
            .where(
                Meeting.owner_id == owner_id,
                Meeting.status == "scheduled",
                Meeting.end_at <= datetime.now(timezone.utc),
            )
            .values(status="completed")
        )

        if result.rowcount:
            await db.commit()
        else:
            await db.rollback()

    @staticmethod
    def _serialize(
        meeting: Meeting,
        attendees: list[MeetingAttendee] | None = None,
    ) -> dict[str, Any]:

        return {
            "id": meeting.id,
            "title": meeting.title,
            "description": meeting.description,
            "start_at": meeting.start_at,
            "end_at": meeting.end_at,
            "timezone": meeting.timezone,
            "google_event_id": meeting.google_event_id,
            "google_meet_url": meeting.google_meet_url,
            "status": meeting.status,
            "created_at": meeting.created_at,
            "attendees": [
                {
                    "display_name": attendee.display_name,
                    "email": attendee.email,
                    "rsvp_status": attendee.rsvp_status,
                }
                for attendee in (attendees or [])
            ],
        }

    async def list_meetings(
        self,
        db: AsyncSession,
        owner_id: UUID,
        status: str | None = None,
        start_at: datetime | None = None,
        end_at: datetime | None = None,
        limit: int = 50,
        offset: int = 0,
    ):

        if start_at and (start_at.tzinfo is None or start_at.utcoffset() is None):
            raise ValueError("start_at must include timezone information.")

        if end_at and (end_at.tzinfo is None or end_at.utcoffset() is None):
            raise ValueError("end_at must include timezone information.")

        if start_at and end_at and end_at <= start_at:
            raise ValueError("end_at must be after start_at.")

        await self._complete_elapsed_meetings(db, owner_id)

        meetings, total, attendees = await meeting_repository.list_owned_meetings(
            db=db,
            owner_id=owner_id,
            status=status,
            start_at=start_at,
            end_at=end_at,
            limit=limit,
            offset=offset,
        )

        return {
            "items": [
                self._serialize(
                    meeting,
                    attendees.get(meeting.id, []),
                )
                for meeting in meetings
            ],
            "total": total,
            "limit": limit,
            "offset": offset,
        }

    async def get_meeting(
        self,
        db: AsyncSession,
        owner_id: UUID,
        meeting_id: UUID,
    ):

        await self._complete_elapsed_meetings(db, owner_id)

        meeting = await meeting_repository.get_owned_meeting(
            db,
            owner_id,
            meeting_id,
        )

        if meeting is None:
            return None

        attendees = await meeting_repository.get_meeting_attendees(
            db,
            [meeting.id],
        )

        return self._serialize(
            meeting,
            attendees.get(meeting.id, []),
        )

    async def update_meeting(
        self,
        db: AsyncSession,
        user: User,
        meeting_id: UUID,
        payload: MeetingUpdateRequest,
    ):

        meeting = await meeting_repository.get_owned_meeting(
            db,
            user.id,
            meeting_id,
        )

        if meeting is None:
            return None

        if meeting.status == "cancelled":
            raise ValueError("Cancelled meetings cannot be updated.")

        values = payload.model_dump(exclude_unset=True)

        if not values:
            return await self.get_meeting(
                db,
                user.id,
                meeting_id,
            )

        start_at = values.get(
            "start_at",
            meeting.start_at,
        )

        end_at = values.get(
            "end_at",
            meeting.end_at,
        )

        timezone = values.get(
            "timezone",
            meeting.timezone,
        )

        self._validate_meeting_times(
            start_at,
            end_at,
            timezone,
        )

        # Synchronize Google Calendar before updating the
        # local database record.

        if meeting.google_event_id:

            event_updates = {}

            if "title" in values:
                event_updates["summary"] = values["title"]

            if "description" in values:
                event_updates["description"] = values["description"]

            if any(field in values for field in ("start_at", "end_at", "timezone")):
                event_updates["start"] = {
                    "dateTime": start_at.isoformat(),
                    "timeZone": timezone,
                }

                event_updates["end"] = {
                    "dateTime": end_at.isoformat(),
                    "timeZone": timezone,
                }

            if event_updates:
                await self.calendar_client.update_event(
                    user=user,
                    event_id=meeting.google_event_id,
                    updates=event_updates,
                )

        await meeting_repository.update_meeting_record(
            db,
            meeting,
            values,
        )

        return await self.get_meeting(
            db,
            user.id,
            meeting_id,
        )

    async def cancel_meeting(
        self,
        db: AsyncSession,
        user: User,
        meeting_id: UUID,
    ):

        meeting = await meeting_repository.get_owned_meeting(
            db,
            user.id,
            meeting_id,
        )

        if meeting is None:
            return None

        if meeting.status == "cancelled":
            return await self.get_meeting(
                db,
                user.id,
                meeting_id,
            )

        if meeting.google_event_id:
            await self.calendar_client.delete_event(
                user=user,
                event_id=meeting.google_event_id,
            )

        await meeting_repository.mark_meeting_cancelled(
            db,
            meeting,
        )

        return await self.get_meeting(
            db,
            user.id,
            meeting_id,
        )

    @staticmethod
    def _validate_meeting_times(
        start_at: datetime,
        end_at: datetime,
        timezone: str,
    ):

        if (
            start_at.tzinfo is None
            or start_at.utcoffset() is None
            or end_at.tzinfo is None
            or end_at.utcoffset() is None
        ):
            raise ValueError("Meeting times must include timezone information.")

        if end_at <= start_at:
            raise ValueError("Meeting end time must be after start time.")

        try:
            ZoneInfo(timezone)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Invalid meeting timezone.") from exc


meeting_service = MeetingService()
