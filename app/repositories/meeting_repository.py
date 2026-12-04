from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.meeting import Meeting, MeetingAttendee

from sqlalchemy import select


# Persist a Google Calendar event and its attendees.
async def create_meeting_record(
    db: AsyncSession,
    owner_id: UUID,
    title: str,
    description: str | None,
    start_at: datetime,
    end_at: datetime,
    timezone: str,
    google_event: dict[str, Any],
    attendees: list[dict[str, str]],
    google_meet_url: str | None,
):

    meeting = Meeting(
        owner_id=owner_id,
        title=title,
        description=description,
        start_at=start_at,
        end_at=end_at,
        timezone=timezone,
        google_event_id=google_event["id"],
        google_meet_url=google_meet_url,
        status="scheduled",
    )

    db.add(meeting)

    try:
        # Generate the Meeting UUID before adding attendees.
        await db.flush()

        for attendee in attendees:
            db.add(
                MeetingAttendee(
                    meeting_id=meeting.id,
                    display_name=attendee.get("display_name"),
                    email=attendee["email"].strip().lower(),
                    rsvp_status="needsAction",
                )
            )

        await db.commit()
        await db.refresh(meeting)

        return meeting

    except Exception:
        await db.rollback()
        raise


# Find a Recallo meeting using its Google Calendar event ID.
async def get_by_google_event_id(
    db: AsyncSession,
    owner_id: UUID,
    event_id: str,
):

    result = await db.execute(
        select(Meeting).where(
            Meeting.owner_id == owner_id,
            Meeting.google_event_id == event_id,
        )
    )

    return result.scalar_one_or_none()


# Update locally stored attendee RSVP statuses.
async def sync_attendee_rsvp_statuses(
    db: AsyncSession,
    meeting_id: UUID,
    status_by_email: dict[str, str],
):

    allowed_statuses = {
        "needsAction",
        "accepted",
        "declined",
        "tentative",
    }

    result = await db.execute(
        select(MeetingAttendee).where(MeetingAttendee.meeting_id == meeting_id)
    )

    attendees = list(result.scalars().all())

    updated_count = 0

    for attendee in attendees:
        email = attendee.email.strip().lower()

        new_status = status_by_email.get(email)

        if new_status in allowed_statuses and attendee.rsvp_status != new_status:
            attendee.rsvp_status = new_status
            updated_count += 1

    if updated_count:
        await db.commit()

    return attendees, updated_count
