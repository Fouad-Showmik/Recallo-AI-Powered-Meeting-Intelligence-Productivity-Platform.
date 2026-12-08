from datetime import date
from typing import Any

from fastapi.encoders import jsonable_encoder
from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from app.database.session import AsyncSessionLocal
from app.mcp_server.dependencies import get_authenticated_mcp_user
from app.services.analytics_service import (
    get_analytics_overview as get_analytics_overview_service,
    get_meeting_frequency as get_meeting_frequency_service,
    get_action_item_analytics as get_action_item_analytics_service,
    get_productivity_report as get_productivity_report_service,
)


def _parse_optional_date(
    value: str | None,
    field_name: str,
) -> date | None:
    """Parse an optional YYYY-MM-DD date supplied to an MCP tool."""

    if value is None:
        return None

    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field_name} must use YYYY-MM-DD format.") from exc


def _validate_date_range(
    start_date: date | None,
    end_date: date | None,
) -> None:
    if start_date and end_date and start_date > end_date:
        raise ValueError("start_date cannot be later than end_date.")


def _serialize_result(result: Any) -> dict:
    """Convert analytics schemas and nested date values into JSON-safe data."""

    serialized = jsonable_encoder(result)

    if not isinstance(serialized, dict):
        raise TypeError("Analytics service returned an unexpected result.")

    return serialized


def register_analytics_tools(mcp: MCPServer) -> None:
    """Register authenticated, read-only productivity analytics tools."""

    @mcp.tool()
    async def get_analytics_overview(
        ctx: Context,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """
        Retrieve meeting, transcript, and action-item statistics
        for the authenticated Recallo user's workspace.

        Dates must use YYYY-MM-DD format. When omitted, the analytics
        service applies its default reporting period.
        """

        parsed_start = _parse_optional_date(start_date, "start_date")
        parsed_end = _parse_optional_date(end_date, "end_date")
        _validate_date_range(parsed_start, parsed_end)

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(ctx, db)

            result = await get_analytics_overview_service(
                db=db,
                owner_id=user.id,
                start_date=parsed_start,
                end_date=parsed_end,
                timezone=user.timezone or "Asia/Dhaka",
            )

        return _serialize_result(result)

    @mcp.tool()
    async def get_meeting_frequency(
        ctx: Context,
        group_by: str = "week",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """
        Retrieve meeting frequency grouped by day, week, or month
        for the authenticated Recallo user.
        """

        if group_by not in {"day", "week", "month"}:
            raise ValueError("group_by must be one of: day, week, month.")

        parsed_start = _parse_optional_date(start_date, "start_date")
        parsed_end = _parse_optional_date(end_date, "end_date")
        _validate_date_range(parsed_start, parsed_end)

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(ctx, db)

            result = await get_meeting_frequency_service(
                db=db,
                owner_id=user.id,
                group_by=group_by,
                start_date=parsed_start,
                end_date=parsed_end,
                timezone=user.timezone or "Asia/Dhaka",
            )

        return _serialize_result(result)

    @mcp.tool()
    async def get_action_item_analytics(
        ctx: Context,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """
        Retrieve action-item status statistics, overdue counts,
        and assignee workload for the authenticated Recallo user.
        """

        parsed_start = _parse_optional_date(start_date, "start_date")
        parsed_end = _parse_optional_date(end_date, "end_date")
        _validate_date_range(parsed_start, parsed_end)

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(ctx, db)

            result = await get_action_item_analytics_service(
                db=db,
                owner_id=user.id,
                start_date=parsed_start,
                end_date=parsed_end,
                timezone=user.timezone or "Asia/Dhaka",
            )

        return _serialize_result(result)

    @mcp.tool()
    async def get_productivity_report(
        ctx: Context,
        group_by: str = "week",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """
        Retrieve a combined productivity report containing
        meeting overview, meeting frequency, and action-item analytics.
        """

        if group_by not in {"day", "week", "month"}:
            raise ValueError("group_by must be one of: day, week, month.")

        parsed_start = _parse_optional_date(start_date, "start_date")
        parsed_end = _parse_optional_date(end_date, "end_date")
        _validate_date_range(parsed_start, parsed_end)

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(ctx, db)

            result = await get_productivity_report_service(
                db=db,
                owner_id=user.id,
                group_by=group_by,
                start_date=parsed_start,
                end_date=parsed_end,
                timezone=user.timezone or "Asia/Dhaka",
            )

        return _serialize_result(result)
