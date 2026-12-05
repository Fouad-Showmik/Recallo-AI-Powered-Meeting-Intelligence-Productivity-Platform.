from datetime import datetime
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from app.database.session import AsyncSessionLocal
from app.mcp_server.dependencies import (
    get_authenticated_mcp_user,
    require_approved_action,
)
from app.services.calendar_service import CalendarService

calendar_service = CalendarService()


# Parse an ISO-8601 datetime string.
def parse_datetime(value: str):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))

    except ValueError as exc:
        raise ValueError(f"Invalid ISO-8601 datetime: {value}") from exc


# Register calendar-related MCP tools.
def register_calendar_tools(mcp: MCPServer):

    # Find available meeting slots in the authenticated
    # user's primary Google Calendar.

    # Does not inspect other participants' calendars.
    @mcp.tool()
    async def get_available_slots(
        ctx: Context,
        start_at: str,
        end_at: str,
        timezone: str = "Asia/Dhaka",
        meeting_duration_minutes: int = 30,
        slot_interval_minutes: int = 15,
    ):

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(
                ctx,
                db,
            )

        slots = await calendar_service.get_available_slots(
            user=user,
            start_at=parse_datetime(start_at),
            end_at=parse_datetime(end_at),
            timezone=timezone,
            meeting_duration_minutes=meeting_duration_minutes,
            slot_interval_minutes=slot_interval_minutes,
        )

        return {
            "timezone": timezone,
            "slots": slots,
            "total_slots": len(slots),
        }

    # Create a Google Calendar meeting and send invitations.
    # Requires an explicit approval grant from the
    # authenticated Recallo application.
    @mcp.tool()
    async def create_meeting_event(
        ctx: Context,
        title: str,
        start_at: str,
        end_at: str,
        attendees: list[dict[str, str]],
        timezone: str = "Asia/Dhaka",
        description: str | None = None,
    ):

        async with AsyncSessionLocal() as db:
            user, identity = await get_authenticated_mcp_user(
                ctx,
                db,
            )

            try:
                require_approved_action(
                    identity,
                    "create_meeting_event",
                )

            except PermissionError as exc:
                return {
                    "status": "approval_required",
                    "message": str(exc),
                }

            return await calendar_service.create_meeting(
                db=db,
                user=user,
                title=title,
                start_at=parse_datetime(start_at),
                end_at=parse_datetime(end_at),
                timezone=timezone,
                attendees=attendees,
                description=description,
            )

    # Synchronize attendee RSVP statuses from Google Calendar
    # into Recallo's database.
    @mcp.tool()
    async def sync_attendee_responses(
        ctx: Context,
        event_id: str,
    ):

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(
                ctx,
                db,
            )

            return await calendar_service.sync_attendee_responses(
                db=db,
                user=user,
                event_id=event_id,
            )
