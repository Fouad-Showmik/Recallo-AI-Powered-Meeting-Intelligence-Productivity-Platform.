from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.models.user import User
from app.database.session import get_db
from app.repositories import action_item_repository
from app.schemas.action_item import (
    ActionItemListResponse,
    ActionItemResponse,
    ActionItemStatus,
    ActionItemUpdateRequest,
)

router = APIRouter(prefix="/action-items", tags=["Action Items"])


@router.get("", response_model=ActionItemListResponse)
async def list_action_items(
    item_status: ActionItemStatus | None = Query(default=None, alias="status"),
    search: str | None = Query(default=None, max_length=250),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows, total = await action_item_repository.list_owned_action_items(
        db=db,
        owner_id=current_user.id,
        status=item_status,
        search=search,
        limit=limit,
        offset=offset,
    )

    return ActionItemListResponse(
        items=[
            ActionItemResponse(
                id=item.id,
                meeting_id=item.meeting_id,
                meeting_title=meeting_title,
                description=item.description,
                assignee_name=item.assignee_name,
                assignee_email=item.assignee_email,
                due_date=item.due_date,
                status=item.status,
                confidence=item.confidence,
                created_at=item.created_at,
            )
            for item, meeting_title in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch("/{action_item_id}", response_model=ActionItemResponse)
async def update_action_item(
    action_item_id: UUID,
    payload: ActionItemUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    values = payload.model_dump(exclude_unset=True)
    if not values:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide at least one field to update.",
        )

    # Explicit nulls are allowed only for nullable fields.
    for field in ("description", "status"):
        if field in values and values[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"{field} cannot be null.",
            )

    if "assignee_email" in values and values["assignee_email"] is not None:
        values["assignee_email"] = str(values["assignee_email"]).lower()

    result = await action_item_repository.update_owned_action_item(
        db=db,
        owner_id=current_user.id,
        action_item_id=action_item_id,
        values=values,
    )

    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Action item not found.",
        )

    item, meeting_title = result
    return ActionItemResponse(
        id=item.id,
        meeting_id=item.meeting_id,
        meeting_title=meeting_title,
        description=item.description,
        assignee_name=item.assignee_name,
        assignee_email=item.assignee_email,
        due_date=item.due_date,
        status=item.status,
        confidence=item.confidence,
        created_at=item.created_at,
    )
