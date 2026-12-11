import json
import logging
from collections.abc import Collection, Mapping, Sequence
from typing import Any, Literal
from uuid import UUID

from app.clients.mcp.client_manager import MCPClientManager
from datetime import date

logger = logging.getLogger(__name__)


# ============================================================
# EXCEPTIONS
# ============================================================


class RecalloMCPError(RuntimeError):
    """Raised when a Recallo MCP operation fails."""


class RecalloMCPApprovalError(PermissionError):
    """Raised when an operation lacks an approved action grant."""


# ============================================================
# MCP RESPONSE PARSING
# ============================================================


def parse_mcp_response(result: Any) -> dict[str, Any]:
    """
    Extract a dictionary from an MCP CallToolResult.

    Supports:
    - Structured MCP responses
    - JSON returned through TextContent
    """

    if result is None:
        raise RecalloMCPError("The MCP server returned an empty response.")

    if getattr(result, "is_error", False):

        error_messages = [
            block.text
            for block in (getattr(result, "content", None) or [])
            if hasattr(block, "text")
        ]

        error_message = " ".join(error_messages) or "Unknown MCP tool execution error."

        raise RecalloMCPError(error_message)

    structured_content = getattr(
        result,
        "structured_content",
        None,
    )

    if structured_content is not None:

        if isinstance(structured_content, dict):
            return structured_content

        raise RecalloMCPError("Unexpected structured MCP response type.")

    for block in getattr(result, "content", None) or []:

        if not hasattr(block, "text"):
            continue

        try:
            payload = json.loads(block.text)

        except json.JSONDecodeError:
            continue

        if isinstance(payload, dict):
            return payload

    raise RecalloMCPError("Could not extract a JSON object from the MCP response.")


# ============================================================
# RECALLO MCP ADAPTER
# ============================================================
def validate_analytics_date_range(
    start_date: str | None,
    end_date: str | None,
) -> None:
    """Validate optional ISO date filters for analytics tools."""

    for field_name, value in (
        ("start_date", start_date),
        ("end_date", end_date),
    ):
        if value is None:
            continue

        try:
            parsed = date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(
                f"{field_name} must use YYYY-MM-DD format."
            ) from exc

        if parsed.isoformat() != value:
            raise ValueError(
                f"{field_name} must use YYYY-MM-DD format."
            )

    if start_date and end_date and start_date > end_date:
        raise ValueError(
            "start_date cannot be later than end_date."
        )

class RecalloMCPTools:
    """
    Adapter for invoking Recallo MCP operations.

    This class keeps LangGraph independent of:
    - MCP transport implementation
    - MCP connection lifecycle
    - MCP response serialization
    - Signed identity header generation

    Each operation creates a short-lived MCP client.
    This also ensures the signed identity context is refreshed
    for every operation.
    """

    def __init__(
        self,
        user_id: UUID | str,
        approved_actions: Collection[str] | None = None,
    ):
        try:
            self.user_id = user_id if isinstance(user_id, UUID) else UUID(str(user_id))

        except ValueError as exc:
            raise ValueError("A valid authenticated user UUID is required.") from exc

        self.approved_actions = frozenset(approved_actions or ())

    # --------------------------------------------------------
    # Internal MCP execution
    # --------------------------------------------------------

    async def _call(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        required_approval: str | None = None,
    ) -> dict[str, Any]:
        """
        Execute an MCP tool and normalize its response.

        Approval grants are forwarded only for the specific
        operation that requires them.
        """

        manager_approved_actions: set[str] = set()

        if required_approval:

            if required_approval not in self.approved_actions:
                raise RecalloMCPApprovalError(
                    f"Approval is required for: {required_approval}"
                )

            manager_approved_actions.add(required_approval)

        try:

            async with MCPClientManager(
                user_id=self.user_id,
                approved_actions=manager_approved_actions,
            ) as manager:

                result = await manager.call_tool(
                    tool_name,
                    arguments,
                )

            return parse_mcp_response(result)

        except (RecalloMCPError, RecalloMCPApprovalError):
            raise

        except Exception as exc:

            logger.exception(
                "Recallo MCP operation failed: %s",
                tool_name,
            )

            raise RecalloMCPError(f"Failed to execute MCP tool: {tool_name}") from exc

    # ========================================================
    # PARTICIPANT OPERATIONS
    # ========================================================

    async def list_participant_groups(self) -> list[str]:
        """Return the authenticated user's participant group names."""
        result = await self._call(
            tool_name="list_participant_groups",
            arguments={},
        )
        groups = result.get("groups", [])
        return [str(name) for name in groups if str(name).strip()]

    async def resolve_participant(
        self,
        display_name: str | None = None,
        email: str | None = None,
    ) -> dict[str, Any]:
        """
        Search the authenticated user's Participant Directory
        and calendar attendee history.
        """

        if not display_name and not email:
            raise ValueError("A participant name or email is required.")

        arguments = {
            "display_name": display_name,
            "email": email,
        }

        return await self._call(
            tool_name="resolve_participant",
            arguments=arguments,
        )

    async def confirm_participant(
        self,
        display_name: str,
        email: str,
        source: Literal[
            "user_provided",
            "calendar_history",
        ] = "user_provided",
    ) -> dict[str, Any]:
        """
        Save a participant after explicit user confirmation.

        The backend must issue the confirmation grant before
        this operation can execute.
        """

        return await self._call(
            tool_name="confirm_participant",
            arguments={
                "display_name": display_name,
                "email": email,
                "source": source,
            },
            required_approval="confirm_participant",
        )

    # ========================================================
    # CALENDAR AVAILABILITY
    # ========================================================

    async def get_available_slots(
        self,
        start_at: str,
        end_at: str,
        meeting_duration_minutes: int = 30,
        slot_interval_minutes: int = 15,
        timezone: str = "Asia/Dhaka",
    ) -> dict[str, Any]:
        """
        Retrieve available time slots from the authenticated
        user's primary Google Calendar.
        """

        if meeting_duration_minutes <= 0:
            raise ValueError("Meeting duration must be positive.")

        if slot_interval_minutes <= 0:
            raise ValueError("Slot interval must be positive.")

        return await self._call(
            tool_name="get_available_slots",
            arguments={
                "start_at": start_at,
                "end_at": end_at,
                "meeting_duration_minutes": (meeting_duration_minutes),
                "slot_interval_minutes": (slot_interval_minutes),
                "timezone": timezone,
            },
        )

    # ========================================================
    # MEETING CREATION
    # ========================================================

    async def create_meeting_event(
        self,
        title: str,
        start_at: str,
        end_at: str,
        attendees: Sequence[Mapping[str, str]],
        description: str | None = None,
        timezone: str = "Asia/Dhaka",
    ) -> dict[str, Any]:
        """
        Create a Google Calendar event and Google Meet link.

        Requires an explicit backend-issued approval grant.
        """

        if not title.strip():
            raise ValueError("Meeting title is required.")

        if not attendees:
            raise ValueError("At least one meeting attendee is required.")

        normalized_attendees = []

        for attendee in attendees:

            email = attendee.get("email")

            if not email:
                raise ValueError("Every attendee must have an email address.")

            normalized_attendees.append(
                {
                    "email": email,
                    "displayName": attendee.get(
                        "displayName",
                        attendee.get("display_name", ""),
                    ),
                }
            )

        return await self._call(
            tool_name="create_meeting_event",
            arguments={
                "title": title,
                "start_at": start_at,
                "end_at": end_at,
                "attendees": normalized_attendees,
                "description": description,
                "timezone": timezone,
            },
            required_approval="create_meeting_event",
        )

    # ========================================================
    # PERSISTENT MEETING MEMORY
    # ========================================================

    async def search_meeting_memory(
        self,
        query: str,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Search the authenticated user's previous meeting transcripts."""

        query = query.strip()

        if not query:
            raise ValueError("Meeting memory search query cannot be empty.")

        if len(query) > 2000:
            raise ValueError("Search query cannot exceed 2000 characters.")

        if not 1 <= limit <= 10:
            raise ValueError("Search limit must be between 1 and 10.")

        return await self._call(
            tool_name="search_meeting_memory",
            arguments={
                "query": query,
                "limit": limit,
            },
        )


    # ========================================================
    # PRODUCTIVITY ANALYTICS
    # ========================================================

    async def get_analytics_overview(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve the authenticated user's analytics overview."""

        validate_analytics_date_range(start_date, end_date)

        arguments = {}

        if start_date:
            arguments["start_date"] = start_date

        if end_date:
            arguments["end_date"] = end_date

        return await self._call(
            tool_name="get_analytics_overview",
            arguments=arguments,
        )

    async def get_meeting_frequency(
        self,
        group_by: Literal["day", "week", "month"] = "week",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve daily, weekly, or monthly meeting frequency."""

        if group_by not in {"day", "week", "month"}:
            raise ValueError(
                "group_by must be day, week, or month."
            )

        validate_analytics_date_range(start_date, end_date)

        arguments: dict[str, Any] = {
            "group_by": group_by,
        }

        if start_date:
            arguments["start_date"] = start_date

        if end_date:
            arguments["end_date"] = end_date

        return await self._call(
            tool_name="get_meeting_frequency",
            arguments=arguments,
        )

    async def get_action_item_analytics(
        self,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve action-item status and assignee workload analytics."""

        validate_analytics_date_range(start_date, end_date)

        arguments = {}

        if start_date:
            arguments["start_date"] = start_date

        if end_date:
            arguments["end_date"] = end_date

        return await self._call(
            tool_name="get_action_item_analytics",
            arguments=arguments,
        )

    async def get_productivity_report(
        self,
        group_by: Literal["day", "week", "month"] = "week",
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve the combined productivity analytics report."""

        if group_by not in {"day", "week", "month"}:
            raise ValueError(
                "group_by must be day, week, or month."
            )

        validate_analytics_date_range(start_date, end_date)

        arguments: dict[str, Any] = {
            "group_by": group_by,
        }

        if start_date:
            arguments["start_date"] = start_date

        if end_date:
            arguments["end_date"] = end_date

        return await self._call(
            tool_name="get_productivity_report",
            arguments=arguments,
        )

    # ========================================================
    # RSVP SYNCHRONIZATION
    # ========================================================

    async def sync_attendee_responses(
        self,
        event_id: str,
    ) -> dict[str, Any]:
        """
        Retrieve Google Calendar attendee responses
        and synchronize them with Recallo's database.
        """

        if not event_id.strip():
            raise ValueError("Google event ID is required.")

        return await self._call(
            tool_name="sync_attendee_responses",
            arguments={
                "event_id": event_id,
            },
        )


__all__ = [
    "RecalloMCPTools",
    "RecalloMCPError",
    "RecalloMCPApprovalError",
]
