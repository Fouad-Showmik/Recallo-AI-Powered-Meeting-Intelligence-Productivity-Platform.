from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.clients.google.calendar_client import (
    GoogleCalendarError,
)
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.calendar import (
    AvailabilityRequest,
    AvailabilityResponse,
    AvailableSlot,
    CreateMeetingRequest,
    MeetingEventResponse,
)
from app.services.calendar_service import CalendarService
from app.schemas.calendar import RSVPSyncResponse

router = APIRouter(
    prefix="/calendar",
    tags=["Calendar"],
)

calendar_service = CalendarService()

# Retrieve available meeting slots from the
# requesting user's primary Google Calendar.


@router.post(
    "/availability",
    response_model=AvailabilityResponse,
)
async def get_availability(
    payload: AvailabilityRequest,
    current_user: User = Depends(get_current_user),
):

    try:
        slots = await calendar_service.get_available_slots(
            user=current_user,
            start_at=payload.start_at,
            end_at=payload.end_at,
            timezone=payload.timezone,
            meeting_duration_minutes=(payload.meeting_duration_minutes),
            slot_interval_minutes=payload.slot_interval_minutes,
        )

        return AvailabilityResponse(
            timezone=payload.timezone,
            slots=[AvailableSlot(**slot) for slot in slots],
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except GoogleCalendarError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.post(
    "/events",
    response_model=MeetingEventResponse,
    status_code=status.HTTP_201_CREATED,
)

# Create a Google Calendar event after explicit user approval.
async def create_meeting(
    payload: CreateMeetingRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    if not payload.user_approved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=("Meeting creation requires explicit user approval."),
        )

    try:
        result = await calendar_service.create_meeting(
            db=db,
            user=current_user,
            title=payload.title,
            description=payload.description,
            start_at=payload.start_at,
            end_at=payload.end_at,
            timezone=payload.timezone,
            attendees=[
                attendee.model_dump(exclude_none=True) for attendee in payload.attendees
            ],
        )

        return MeetingEventResponse(**result)

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    except GoogleCalendarError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


#Synchronize meeting attendee responses from Google Calendar.
@router.post(
    "/events/{event_id}/sync-rsvps",
    response_model=RSVPSyncResponse,
)
async def sync_meeting_rsvps(
    event_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        result = await calendar_service.sync_attendee_responses(
            db=db,
            user=current_user,
            event_id=event_id,
        )

        return result

    except LookupError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except GoogleCalendarError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc