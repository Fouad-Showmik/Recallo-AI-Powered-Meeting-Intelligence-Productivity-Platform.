from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.participant import Participant
from app.database.models.meeting import Meeting, MeetingAttendee

# Find a participant by email in the user's directory.
async def get_by_email(
    db: AsyncSession,
    owner_id: UUID,
    normalized_email: str,
):

    result = await db.execute(
        select(Participant).where(
            Participant.owner_id == owner_id,
            Participant.normalized_email == normalized_email,
        )
    )

    return result.scalar_one_or_none()

# Search the user's Participant Directory by display name.
async def search_by_name(
    db: AsyncSession,
    owner_id: UUID,
    name: str,
):

    normalized_name = name.strip().lower()

    result = await db.execute(
        select(Participant)
        .where(
            Participant.owner_id == owner_id,
            func.lower(Participant.display_name).contains(
                normalized_name,
                autoescape=True,
            ),
        )
        .order_by(Participant.display_name.asc())
    )

    return list(result.scalars().all())

#Search attendees from the user's previous Google Calendar events.

#These are candidate matches, not verified identities.
async def search_historical_attendees(
    db: AsyncSession,
    owner_id: UUID,
    name: str,
):

    normalized_name = name.strip().lower()

    result = await db.execute(
        select(
            MeetingAttendee.display_name,
            MeetingAttendee.email,
            Meeting.start_at,
        )
        .join(
            Meeting,
            MeetingAttendee.meeting_id == Meeting.id,
        )
        .where(
            Meeting.owner_id == owner_id,
            MeetingAttendee.display_name.is_not(None),
            func.lower(
                MeetingAttendee.display_name
            ).contains(
                normalized_name,
                autoescape=True,
            ),
        )
        .order_by(Meeting.start_at.desc())
    )

    return list(result.all())

# Save a participant in the user's directory.
async def create(
    db: AsyncSession,
    participant: Participant,
):

    db.add(participant)

    try:
        await db.commit()
        await db.refresh(participant)

    except Exception:
        await db.rollback()
        raise

    return participant