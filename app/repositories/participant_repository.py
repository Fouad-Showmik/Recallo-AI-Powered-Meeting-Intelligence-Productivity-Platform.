from uuid import UUID

from sqlalchemy import and_, delete, func, or_, select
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


# Search attendees from the user's previous Google Calendar events.


# These are candidate matches, not verified identities.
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
            func.lower(MeetingAttendee.display_name).contains(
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


async def list_owned_participants(
    db: AsyncSession,
    owner_id: UUID,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
):
    """List the authenticated user's participant directory."""

    filters = [Participant.owner_id == owner_id]

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            (Participant.display_name.ilike(pattern))
            | (Participant.email.ilike(pattern))
        )

    total = int(
        await db.scalar(select(func.count(Participant.id)).where(*filters)) or 0
    )

    result = await db.execute(
        select(
            Participant,
            func.count(func.distinct(Meeting.id)).label("meeting_count"),
        )
        .outerjoin(
            MeetingAttendee,
            or_(
                MeetingAttendee.participant_id == Participant.id,
                func.lower(MeetingAttendee.email) == Participant.normalized_email,
            ),
        )
        .outerjoin(
            Meeting,
            and_(
                Meeting.id == MeetingAttendee.meeting_id,
                Meeting.owner_id == owner_id,
            ),
        )
        .where(*filters)
        .group_by(Participant.id)
        .order_by(func.lower(Participant.display_name).asc())
        .offset(offset)
        .limit(limit)
    )

    return result.all(), total


async def get_owned_participant(
    db: AsyncSession,
    owner_id: UUID,
    participant_id: UUID,
) -> Participant | None:
    return await db.scalar(
        select(Participant).where(
            Participant.id == participant_id,
            Participant.owner_id == owner_id,
        )
    )


async def delete_owned_participant(
    db: AsyncSession,
    owner_id: UUID,
    participant_id: UUID,
) -> bool:
    result = await db.execute(
        delete(Participant).where(
            Participant.id == participant_id,
            Participant.owner_id == owner_id,
        )
    )
    await db.commit()
    return bool(result.rowcount)
