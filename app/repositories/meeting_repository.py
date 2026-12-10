from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.meeting import Meeting, MeetingAttendee
from app.database.models.participant import Participant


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
        await db.flush()

        attendee_emails = {
            attendee["email"].strip().lower()
            for attendee in attendees
            if attendee.get("email")
        }
        participant_result = await db.scalars(
            select(Participant).where(
                Participant.owner_id == owner_id,
                Participant.normalized_email.in_(attendee_emails),
            )
        ) if attendee_emails else []
        participants_by_email = {
            participant.normalized_email: participant
            for participant in participant_result
        }

        for attendee in attendees:
            normalized_email = attendee["email"].strip().lower()
            participant = participants_by_email.get(normalized_email)
            db.add(
                MeetingAttendee(
                    meeting_id=meeting.id,
                    participant_id=participant.id if participant else None,
                    display_name=attendee.get("display_name"),
                    email=normalized_email,
                    rsvp_status="needsAction",
                )
            )

        await db.commit()
        await db.refresh(meeting)

        return meeting

    except Exception:
        await db.rollback()
        raise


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


async def get_owned_meeting(
    db: AsyncSession,
    owner_id: UUID,
    meeting_id: UUID,
):
    result = await db.execute(
        select(Meeting).where(
            Meeting.id == meeting_id,
            Meeting.owner_id == owner_id,
        )
    )

    return result.scalar_one_or_none()


async def get_meeting_attendees(
    db: AsyncSession,
    meeting_ids: list[UUID],
) -> dict[UUID, list[MeetingAttendee]]:

    if not meeting_ids:
        return {}

    result = await db.execute(
        select(MeetingAttendee)
        .where(
            MeetingAttendee.meeting_id.in_(meeting_ids)
        )
        .order_by(MeetingAttendee.email.asc())
    )

    grouped = {
        meeting_id: []
        for meeting_id in meeting_ids
    }

    for attendee in result.scalars().all():
        grouped.setdefault(
            attendee.meeting_id, []
        ).append(attendee)

    return grouped


async def list_owned_meetings(
    db: AsyncSession,
    owner_id: UUID,
    status: str | None = None,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: int = 50,
    offset: int = 0,
):

    filters = [
        Meeting.owner_id == owner_id
    ]

    if status:
        filters.append(Meeting.status == status)

    if start_at:
        filters.append(Meeting.end_at >= start_at)

    if end_at:
        filters.append(Meeting.start_at <= end_at)

    total_result = await db.execute(
        select(func.count())
        .select_from(Meeting)
        .where(*filters)
    )

    total = int(total_result.scalar_one())

    meetings_result = await db.execute(
        select(Meeting)
        .where(*filters)
        .order_by(Meeting.start_at.desc())
        .offset(offset)
        .limit(limit)
    )

    meetings = list(
        meetings_result.scalars().all()
    )

    attendees = await get_meeting_attendees(
        db,
        [meeting.id for meeting in meetings],
    )

    return meetings, total, attendees


async def update_meeting_record(
    db: AsyncSession,
    meeting: Meeting,
    values: dict[str, Any],
):
    for field, value in values.items():
        setattr(meeting, field, value)

    try:
        await db.commit()
        await db.refresh(meeting)
        return meeting

    except Exception:
        await db.rollback()
        raise


async def mark_meeting_cancelled(
    db: AsyncSession,
    meeting: Meeting,
):
    meeting.status = "cancelled"

    try:
        await db.commit()
        await db.refresh(meeting)
        return meeting

    except Exception:
        await db.rollback()
        raise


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
        select(MeetingAttendee).where(
            MeetingAttendee.meeting_id == meeting_id
        )
    )

    attendees = list(result.scalars().all())

    updated_count = 0

    for attendee in attendees:
        new_status = status_by_email.get(
            attendee.email.strip().lower()
        )

        if (
            new_status in allowed_statuses
            and attendee.rsvp_status != new_status
        ):
            attendee.rsvp_status = new_status
            updated_count += 1

    if updated_count:
        await db.commit()

    return attendees, updated_count