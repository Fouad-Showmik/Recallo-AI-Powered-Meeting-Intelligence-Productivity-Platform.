from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.participant import (
    ParticipantConfirmRequest,
    ParticipantResolutionResponse,
    ParticipantResolveRequest,
    ParticipantResponse,
)
from app.services.participant_service import participant_service

router = APIRouter(
    prefix="/participants",
    tags=["Participants"],
)


@router.post(
    "/resolve",
    response_model=ParticipantResolutionResponse,
)

# Identify a participant using the user's directory
# and previous calendar attendees.
async def resolve_participant(
    payload: ParticipantResolveRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        result = await participant_service.resolve_participant(
            db=db,
            owner_id=current_user.id,
            display_name=payload.display_name,
            email=str(payload.email) if payload.email else None,
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post(
    "/confirm",
    response_model=ParticipantResponse,
    status_code=status.HTTP_201_CREATED,
)

# Save a participant after user confirmation.
async def confirm_participant(
    payload: ParticipantConfirmRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    try:
        participant = await participant_service.confirm_participant(
            db=db,
            owner_id=current_user.id,
            display_name=payload.display_name,
            email=str(payload.email),
            source=payload.source,
        )

        return participant

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
