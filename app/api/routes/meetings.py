from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.clients.google.calendar_client import GoogleCalendarError
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.meeting import (
    MeetingListResponse,
    MeetingResponse,
    MeetingUpdateRequest,
)
from app.services.meeting_service import meeting_service

router = APIRouter(
    prefix="/meetings",
    tags=["Meetings"],
)


@router.get(
    "",
    response_model=MeetingListResponse,
)
async def list_meetings(
    meeting_status: (
        Literal[
            "scheduled",
            "cancelled",
            "completed",
        ]
        | None
    ) = Query(default=None, alias="status"),
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        return await meeting_service.list_meetings(
            db=db,
            owner_id=current_user.id,
            status=meeting_status,
            start_at=start_at,
            end_at=end_at,
            limit=limit,
            offset=offset,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.get(
    "/{meeting_id}",
    response_model=MeetingResponse,
)
async def get_meeting(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    meeting = await meeting_service.get_meeting(
        db=db,
        owner_id=current_user.id,
        meeting_id=meeting_id,
    )

    if meeting is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meeting not found.",
        )

    return meeting


@router.patch(
    "/{meeting_id}",
    response_model=MeetingResponse,
)
async def update_meeting(
    meeting_id: UUID,
    payload: MeetingUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        meeting = await meeting_service.update_meeting(
            db=db,
            user=current_user,
            meeting_id=meeting_id,
            payload=payload,
        )

        if meeting is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Meeting not found.",
            )

        return meeting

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
    "/{meeting_id}/cancel",
    response_model=MeetingResponse,
)
async def cancel_meeting(
    meeting_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        meeting = await meeting_service.cancel_meeting(
            db=db,
            user=current_user,
            meeting_id=meeting_id,
        )

        if meeting is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Meeting not found.",
            )

        return meeting

    except GoogleCalendarError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
