from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_current_user
from app.database.session import get_db
from app.database.models.user import User

from app.schemas.analytics import (
    AnalyticsGroupBy,
    AnalyticsOverview,
    MeetingFrequencyAnalytics,
    ActionItemsAnalytics,
    ProductivityReport,
)

from app.services.analytics_service import (
    get_analytics_overview,
    get_meeting_frequency,
    get_action_item_analytics,
    get_productivity_report,
)

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"],
)


def handle_period_error(exc: ValueError) -> HTTPException:
    return HTTPException(
        status_code=422,
        detail=str(exc),
    )


@router.get(
    "/overview",
    response_model=AnalyticsOverview,
)
async def analytics_overview(
    start_date: date | None = None,
    end_date: date | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the user's meeting and productivity overview."""

    try:
        return await get_analytics_overview(
            db=db,
            owner_id=current_user.id,
            timezone=current_user.timezone or "Asia/Dhaka",
            start_date=start_date,
            end_date=end_date,
        )

    except ValueError as exc:
        raise handle_period_error(exc) from exc


@router.get(
    "/meeting-frequency",
    response_model=MeetingFrequencyAnalytics,
)
async def meeting_frequency(
    start_date: date | None = None,
    end_date: date | None = None,
    group_by: AnalyticsGroupBy = Query("week"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve the user's meeting frequency over time."""

    try:
        return await get_meeting_frequency(
            db=db,
            owner_id=current_user.id,
            timezone=current_user.timezone or "Asia/Dhaka",
            start_date=start_date,
            end_date=end_date,
            group_by=group_by,
        )

    except ValueError as exc:
        raise handle_period_error(exc) from exc


@router.get(
    "/action-items",
    response_model=ActionItemsAnalytics,
)
async def action_item_analytics(
    start_date: date | None = None,
    end_date: date | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve action-item statistics and assignee workload."""

    try:
        return await get_action_item_analytics(
            db=db,
            owner_id=current_user.id,
            timezone=current_user.timezone or "Asia/Dhaka",
            start_date=start_date,
            end_date=end_date,
        )

    except ValueError as exc:
        raise handle_period_error(exc) from exc


@router.get(
    "/productivity-report",
    response_model=ProductivityReport,
)
async def productivity_report(
    start_date: date | None = None,
    end_date: date | None = None,
    group_by: AnalyticsGroupBy = Query("week"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate a combined meeting and productivity report."""

    try:
        return await get_productivity_report(
            db=db,
            owner_id=current_user.id,
            timezone=current_user.timezone or "Asia/Dhaka",
            start_date=start_date,
            end_date=end_date,
            group_by=group_by,
        )

    except ValueError as exc:
        raise handle_period_error(exc) from exc
