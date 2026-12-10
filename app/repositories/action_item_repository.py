from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models.intelligence import ActionItem
from app.database.models.meeting import Meeting


async def list_owned_action_items(
    db: AsyncSession,
    owner_id: UUID,
    status: str | None = None,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
):
    filters = [Meeting.owner_id == owner_id]

    if status:
        filters.append(ActionItem.status == status)

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            ActionItem.description.ilike(pattern)
            | ActionItem.assignee_name.ilike(pattern)
            | ActionItem.assignee_email.ilike(pattern)
            | Meeting.title.ilike(pattern)
        )

    total = int(
        await db.scalar(
            select(func.count(ActionItem.id))
            .join(Meeting, Meeting.id == ActionItem.meeting_id)
            .where(*filters)
        ) or 0
    )

    result = await db.execute(
        select(ActionItem, Meeting.title.label("meeting_title"))
        .join(Meeting, Meeting.id == ActionItem.meeting_id)
        .where(*filters)
        .order_by(
            ActionItem.due_date.asc().nullslast(),
            ActionItem.created_at.desc(),
        )
        .offset(offset)
        .limit(limit)
    )
    return result.all(), total


async def update_owned_action_item(
    db: AsyncSession,
    owner_id: UUID,
    action_item_id: UUID,
    values: dict,
):
    item = await db.scalar(
        select(ActionItem)
        .join(Meeting, Meeting.id == ActionItem.meeting_id)
        .where(
            ActionItem.id == action_item_id,
            Meeting.owner_id == owner_id,
        )
        .with_for_update()
    )

    if item is None:
        return None

    for field, value in values.items():
        setattr(item, field, value)

    await db.commit()
    await db.refresh(item)

    meeting_title = await db.scalar(
        select(Meeting.title).where(
            Meeting.id == item.meeting_id,
            Meeting.owner_id == owner_id,
        )
    )
    return item, meeting_title
