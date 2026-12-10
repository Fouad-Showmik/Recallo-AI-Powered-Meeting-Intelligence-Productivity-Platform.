from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.clients.google.calendar_client import (
    GoogleCalendarClient,
)
from app.database.models.user import User

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.meeting_repository import (
    create_meeting_record,
)


from app.repositories.meeting_repository import (
    get_by_google_event_id,
    sync_attendee_rsvp_statuses,
)


# Business logic for Recallo calendar operations.
class CalendarService:

    def __init__(self):
        self.calendar_client = GoogleCalendarClient()

    # Find available meeting slots using the requesting
    # user's primary Google Calendar.
    # Only the organizer's calendar is checked.

    async def get_available_slots(
        self,
        user: User,
        start_at: datetime,
        end_at: datetime,
        timezone: str,
        meeting_duration_minutes: int = 30,
        slot_interval_minutes: int = 15,
    ):

        # Validate the requested time range.
        if start_at.tzinfo is None or end_at.tzinfo is None:
            raise ValueError("Start and end times must be timezone-aware.")

        if end_at <= start_at:
            raise ValueError("End time must be after start time.")

        if meeting_duration_minutes <= 0:
            raise ValueError("Meeting duration must be greater than zero.")

        if slot_interval_minutes <= 0:
            raise ValueError("Slot interval must be greater than zero.")

        try:
            user_timezone = ZoneInfo(timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError(f"Invalid timezone: {timezone}") from exc

        # Retrieve the organizer's busy periods.
        busy_periods = await self.calendar_client.get_primary_free_busy(
            user=user,
            start_at=start_at,
            end_at=end_at,
            timezone=timezone,
        )

        # Convert Google's busy periods into aware datetimes.
        busy_intervals = []

        for period in busy_periods:
            busy_start = datetime.fromisoformat(period["start"].replace("Z", "+00:00"))

            busy_end = datetime.fromisoformat(period["end"].replace("Z", "+00:00"))

            busy_intervals.append(
                (
                    busy_start.astimezone(UTC),
                    busy_end.astimezone(UTC),
                )
            )

        # Sort busy intervals by their starting time.
        busy_intervals.sort(key=lambda interval: interval[0])

        # Convert the requested search range to UTC.
        search_start = start_at.astimezone(UTC)
        search_end = end_at.astimezone(UTC)

        # Never suggest times that have already passed. If the requested
        # range includes the present, start at the next slot boundary in
        # the user's timezone (for example, 17:07 becomes 17:15).
        local_now = datetime.now(user_timezone)
        rounded_now = local_now.replace(second=0, microsecond=0)
        rounded_minute = (
            (rounded_now.minute + slot_interval_minutes - 1)
            // slot_interval_minutes
        ) * slot_interval_minutes

        if rounded_minute >= 60:
            next_slot_local = rounded_now.replace(minute=0) + timedelta(hours=1)
        else:
            next_slot_local = rounded_now.replace(minute=rounded_minute)

        if next_slot_local < local_now:
            next_slot_local += timedelta(minutes=slot_interval_minutes)

        next_slot_utc = next_slot_local.astimezone(UTC)
        if search_start < next_slot_utc:
            search_start = next_slot_utc

        duration = timedelta(minutes=meeting_duration_minutes)

        interval = timedelta(minutes=slot_interval_minutes)

        available_slots = []

        candidate_start = search_start

        # Generate possible meeting slots.
        while candidate_start + duration <= search_end:

            candidate_end = candidate_start + duration

            # Check whether the candidate overlaps
            # any existing busy period.
            is_busy = any(
                candidate_start < busy_end and candidate_end > busy_start
                for busy_start, busy_end in busy_intervals
            )

            if not is_busy:
                local_start = candidate_start.astimezone(user_timezone)

                local_end = candidate_end.astimezone(user_timezone)

                available_slots.append(
                    {
                        "start_at": local_start.isoformat(),
                        "end_at": local_end.isoformat(),
                        "timezone": timezone,
                    }
                )

            candidate_start += interval

        return available_slots

    # Create a Google Calendar event and persist it in Recallo.
    async def create_meeting(
        self,
        db: AsyncSession,
        user: User,
        title: str,
        start_at: datetime,
        end_at: datetime,
        timezone: str,
        attendees: list[dict[str, str]],
        description: str | None = None,
    ):

        # Create the event in Google Calendar.
        event = await self.calendar_client.create_meeting_event(
            user=user,
            title=title,
            start_at=start_at,
            end_at=end_at,
            timezone=timezone,
            attendees=attendees,
            description=description,
        )

        # Extract Google Meet conference information.
        conference_data = event.get("conferenceData", {})

        entry_points = conference_data.get(
            "entryPoints",
            [],
        )

        google_meet_url = next(
            (
                entry.get("uri")
                for entry in entry_points
                if entry.get("entryPointType") == "video"
            ),
            None,
        )

        conference_status = (
            conference_data.get("createRequest", {}).get("status", {}).get("statusCode")
        )

        # Some responses may expose the Meet URL
        # through the hangoutLink property.
        if not google_meet_url:
            google_meet_url = event.get("hangoutLink")

        # Persist the event in Recallo's database.
        meeting = await create_meeting_record(
            db=db,
            owner_id=user.id,
            title=title,
            description=description,
            start_at=start_at,
            end_at=end_at,
            timezone=timezone,
            google_event=event,
            attendees=attendees,
            google_meet_url=google_meet_url,
        )

        return {
            "meeting_id": str(meeting.id),
            "event_id": event["id"],
            "title": title,
            "status": meeting.status,
            "html_link": event.get("htmlLink"),
            "google_meet_url": google_meet_url,
            "conference_status": conference_status,
        }

    # Retrieve Google Calendar attendee responses
    # and synchronize them with Recallo.
    async def sync_attendee_responses(
        self,
        db: AsyncSession,
        user: User,
        event_id: str,
    ):

        # Find the meeting owned by the current Recallo user.
        meeting = await get_by_google_event_id(
            db=db,
            owner_id=user.id,
            event_id=event_id,
        )

        if meeting is None:
            raise LookupError("Meeting not found in your Recallo account.")

        # Retrieve the latest event from Google Calendar.
        event = await self.calendar_client.get_event(
            user=user,
            event_id=event_id,
        )

        # Extract attendee response statuses.
        status_by_email = {}

        for attendee in event.get("attendees", []):
            email = attendee.get("email")
            response_status = attendee.get("responseStatus")

            if email and response_status:
                status_by_email[email.strip().lower()] = response_status

        # Update the local attendee records.
        attendees, updated_count = await sync_attendee_rsvp_statuses(
            db=db,
            meeting_id=meeting.id,
            status_by_email=status_by_email,
        )

        return {
            "meeting_id": str(meeting.id),
            "event_id": event_id,
            "title": meeting.title,
            "attendee_count": len(attendees),
            "updated_count": updated_count,
            "attendees_omitted": event.get(
                "attendeesOmitted",
                False,
            ),
            "attendees": [
                {
                    "display_name": attendee.display_name,
                    "email": attendee.email,
                    "rsvp_status": attendee.rsvp_status,
                }
                for attendee in attendees
            ],
        }
