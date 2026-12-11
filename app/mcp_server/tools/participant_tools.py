from typing import Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from app.database.models import participant, user
from app.database.session import AsyncSessionLocal
from app.mcp_server.dependencies import (
    get_authenticated_mcp_user,
    require_approved_action,
)
from app.services.participant_service import participant_service
from app.services.participant_group_service import participant_group_service


# Register participant-related MCP tools.
def register_participant_tools(mcp: MCPServer):

    @mcp.tool()
    async def list_participant_groups(ctx: Context):
        """List the authenticated user's saved participant group names."""
        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(ctx, db)
            return {
                "groups": await participant_group_service.list_group_names(
                    db=db,
                    owner_id=user.id,
                )
            }

    # Identify a participant through the authenticated
    # user's Participant Directory and previous meetings.

    # Does not save a new participant automatically.

    @mcp.tool()
    async def resolve_participant(
        ctx: Context,
        display_name: str | None = None,
        email: str | None = None,
    ):

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(
                ctx,
                db,
            )

            return await participant_service.resolve_participant(
                db=db,
                owner_id=user.id,
                display_name=display_name,
                email=email,
            )

    # Save a participant after the user has confirmed
    # their identity and email address.
    @mcp.tool()
    async def confirm_participant(
        ctx: Context,
        display_name: str,
        email: str,
        source: Literal[
            "user_provided",
            "calendar_history",
        ] = "user_provided",
    ):

        async with AsyncSessionLocal() as db:
            user, identity = await get_authenticated_mcp_user(
                ctx,
                db,
            )

            try:
                require_approved_action(
                    identity,
                    "confirm_participant",
                )

            except PermissionError as exc:
                return {
                    "status": "approval_required",
                    "message": str(exc),
                }

            participant = await participant_service.confirm_participant(
                db=db,
                owner_id=user.id,
                display_name=display_name,
                email=email,
                source=source,
            )

            return {
                "status": "saved",
                "participant": (participant_service.serialize_participant(participant)),
            }
