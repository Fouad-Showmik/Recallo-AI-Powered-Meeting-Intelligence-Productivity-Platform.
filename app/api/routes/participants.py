from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.models.user import User
from app.database.session import get_db
from app.schemas.participant import (
    ParticipantConfirmRequest,
    ParticipantDirectoryItem,
    ParticipantDirectoryResponse,
    ParticipantResolutionResponse,
    ParticipantResolveRequest,
    ParticipantResponse,
    ParticipantUpdateRequest,
)
from app.repositories import participant_repository
from app.services.participant_service import participant_service
from app.services.participant_group_service import participant_group_service
from app.schemas.participant_group import (
    ParticipantGroupCreateRequest,
    ParticipantGroupMembersUpdateRequest,
    ParticipantGroupResponse,
    ParticipantGroupUpdateRequest,
)

router = APIRouter(
    prefix="/participants",
    tags=["Participants"],
)


@router.get("/groups", response_model=list[ParticipantGroupResponse])
async def list_participant_groups(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await participant_group_service.list_groups(
        db=db,
        owner_id=current_user.id,
    )


@router.post(
    "/groups",
    response_model=ParticipantGroupResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_participant_group(
    payload: ParticipantGroupCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        group = await participant_group_service.create_group(
            db=db,
            owner_id=current_user.id,
            name=payload.name,
        )
        return {
            "id": group.id,
            "name": group.name,
            "created_at": group.created_at,
            "participants": [],
            "member_count": 0,
        }
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/groups/{group_id}", response_model=ParticipantGroupResponse)
async def rename_participant_group(
    group_id: UUID,
    payload: ParticipantGroupUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        group = await participant_group_service.rename_group(
            db=db,
            owner_id=current_user.id,
            group_id=group_id,
            name=payload.name,
        )
        if group is None:
            raise HTTPException(status_code=404, detail="Participant group not found.")
        groups = await participant_group_service.list_groups(db, current_user.id)
        return next(item for item in groups if item["id"] == group.id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.put("/groups/{group_id}/members", response_model=ParticipantGroupResponse)
async def update_participant_group_members(
    group_id: UUID,
    payload: ParticipantGroupMembersUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        updated = await participant_group_service.replace_members(
            db=db,
            owner_id=current_user.id,
            group_id=group_id,
            participant_ids=payload.participant_ids,
        )
        if not updated:
            raise HTTPException(status_code=404, detail="Participant group not found.")
        groups = await participant_group_service.list_groups(db, current_user.id)
        return next(item for item in groups if item["id"] == group_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_participant_group(
    group_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await participant_group_service.delete_group(
        db=db,
        owner_id=current_user.id,
        group_id=group_id,
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Participant group not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("", response_model=ParticipantDirectoryResponse)
async def list_participants(
    search: str | None = Query(default=None, max_length=150),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows, total = await participant_repository.list_owned_participants(
        db=db,
        owner_id=current_user.id,
        search=search,
        limit=limit,
        offset=offset,
    )

    return ParticipantDirectoryResponse(
        items=[
            ParticipantDirectoryItem(
                id=participant.id,
                display_name=participant.display_name,
                email=participant.email,
                source=participant.source,
                created_at=participant.created_at,
                meeting_count=meeting_count,
            )
            for participant, meeting_count in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch("/{participant_id}", response_model=ParticipantResponse)
async def update_participant(
    participant_id: UUID,
    payload: ParticipantUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    participant = await participant_repository.get_owned_participant(
        db=db,
        owner_id=current_user.id,
        participant_id=participant_id,
    )
    if participant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Participant not found.",
        )

    participant.display_name = payload.display_name
    await db.commit()
    await db.refresh(participant)
    return participant


@router.delete("/{participant_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_participant(
    participant_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    deleted = await participant_repository.delete_owned_participant(
        db=db,
        owner_id=current_user.id,
        participant_id=participant_id,
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Participant not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
