import logging
from datetime import datetime, timezone, timedelta
import re
from typing import Any
from zoneinfo import ZoneInfo

from openai import AsyncOpenAI

from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime
from langgraph.types import interrupt

from app.agents.state import (
    RecalloState,
    RecalloRuntimeContext,
    MeetingRequest,
    ParticipantReference,
)

from app.agents.tools.mcp_tools import (
    RecalloMCPTools,
    RecalloMCPError,
    RecalloMCPApprovalError,
)

from app.core.config import settings


logger = logging.getLogger(__name__)


# ============================================================
# RESPONSE HELPERS
# ============================================================

def assistant_update(
    response_text: str,
    workflow_status: str,
    **updates: Any,
) -> dict[str, Any]:

    return {
        **updates,
        "messages": [
            AIMessage(content=response_text)
        ],
        "response_text": response_text,
        "workflow_status": workflow_status,
    }


def get_message_history(state: RecalloState) -> list[dict]:
    """Convert recent graph messages into OpenAI input."""

    converted = []

    for message in state.get("messages", [])[-12:]:

        if isinstance(message, dict):
            message_type = message.get(
                "type",
                message.get("role"),
            )
            content = message.get("content")

        else:
            message_type = getattr(message, "type", None)
            content = getattr(message, "content", None)

        if message_type in ("human", "user"):
            role = "user"

        elif message_type in ("ai", "assistant"):
            role = "assistant"

        else:
            continue

        if isinstance(content, str):
            text = content

        elif isinstance(content, list):
            text = "\n".join(
                block.get("text", "")
                if isinstance(block, dict)
                else str(block)
                for block in content
            )

        else:
            continue

        if text.strip():
            converted.append({
                "role": role,
                "content": text.strip(),
            })

    return converted


def parse_datetime(value: str) -> datetime:
    """Parse an ISO 8601 timestamp."""

    result = datetime.fromisoformat(value)

    if result.tzinfo is None:
        raise ValueError(
            "Datetime must include a timezone offset."
        )

    return result

def safe_parse_datetime(value: Any) -> datetime | None:
    """Safely parse optional ISO datetime values."""

    if isinstance(value, datetime):
        result = value

    elif isinstance(value, str) and value.strip():
        try:
            result = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )
        except ValueError:
            return None

    else:
        return None

    if result.tzinfo is None or result.utcoffset() is None:
        return None

    return result


def format_slots(slots: list[dict]) -> str:
    """Create a readable available-slot list."""

    if not slots:
        return "No available slots were found."

    lines = []

    for index, slot in enumerate(slots[:8], start=1):

        start = parse_datetime(slot["start_at"])
        end = parse_datetime(slot["end_at"])

        lines.append(
            f"{index}. {start.strftime('%A, %d %B %Y %I:%M %p')} "
            f"- {end.strftime('%I:%M %p')} "
            f"({slot['timezone']})"
        )

    return "\n".join(lines)


def is_availability_count_query(query: str) -> bool:
    return bool(
        re.search(
            r"\b(?:how many|number of|count of)\b"
            r".{0,60}\bslots?\b",
            query,
            re.IGNORECASE,
        )
    )


def is_availability_list_query(query: str) -> bool:
    return bool(
        re.search(
            r"\b(?:show|list|display)\b"
            r".{0,60}\bslots?\b",
            query,
            re.IGNORECASE,
        )
    )

# ============================================================
# OPENAI STRUCTURED EXTRACTION
# ============================================================

MEETING_EXTRACTION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {
            "type": ["string", "null"],
        },
        "description": {
            "type": ["string", "null"],
        },
        "timezone": {
            "type": "string",
        },
        "duration_minutes": {
            "type": "integer",
        },
        "availability_start_at": {
            "type": ["string", "null"],
        },
        "availability_end_at": {
            "type": ["string", "null"],
        },
        "preferred_start_at": {
            "type": ["string", "null"],
        },
        "time_window_specified": {
            "type": "boolean",
        },
        "attendees": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "display_name": {
                        "type": ["string", "null"],
                    },
                    "email": {
                        "type": ["string", "null"],
                    },
                },
                "required": [
                    "display_name",
                    "email",
                ],
            },
        },
        "event_id": {
            "type": ["string", "null"],
        },
    },
    "required": [
        "title",
        "description",
        "timezone",
        "duration_minutes",
        "availability_start_at",
        "availability_end_at",
        "preferred_start_at",
        "time_window_specified",
        "attendees",
        "event_id",
    ],
}


async def extract_request_details_node(
    state: RecalloState,
    runtime: Runtime[RecalloRuntimeContext],
) -> dict[str, Any]:
    """
    Extract meeting requirements from the conversation.

    The LLM extracts information only. It does not
    execute any external operation.
    """

    intent = state.get("intent", "unknown")
    timezone = runtime.context.timezone

    latest_request = state.get("request_text", "").strip()

    availability_context = (
        state.get("availability_context") or {}
    )

    is_count_followup = (
        is_availability_count_query(latest_request)
    )

    is_list_followup = (
        is_availability_list_query(latest_request)
    )

    if (
        intent == "check_availability"
        and availability_context
        and (is_count_followup or is_list_followup)
    ):

        context_status = availability_context.get("status")

        if context_status == "awaiting_time_preference":
            return assistant_update(
                "I haven't checked your calendar yet. "
                "Which time window would you prefer? "
                "You can choose morning, afternoon, "
                "or a specific time.",
                "awaiting_user_input",
                available_slots=[],
                selected_slot=None,
            )

        if context_status == "checked":

            total = availability_context.get(
                "total_available_slots", 0
            )

            duration = availability_context.get(
                "duration_minutes", 30
            )

            if is_count_followup:

                if total == 0:
                    response_text = (
                        "There are no available meeting "
                        "times in the last checked window."
                    )
                else:
                    response_text = (
                        f"There are {total} available "
                        f"{duration}-minute starting times "
                        "in the time window I just checked."
                    )

            else:

                response_text = (
                    f"I found {total} available "
                    f"{duration}-minute starting times. "
                    "Rather than listing every option, "
                    "would you like me to check a specific "
                    "time or a narrower time range?"
                )

            return assistant_update(
                response_text,
                "completed",
                available_slots=[],
                selected_slot=None,
            )

    try:
        local_now = datetime.now(
            ZoneInfo(timezone)
        ).isoformat()

    except Exception:
        logger.exception("Invalid user timezone.")
        return assistant_update(
            "Your configured timezone is invalid. "
            "Please check your account settings.",
            "failed",
            error_code="invalid_timezone",
        )

    saved_group_names: list[str] = []
    if intent == "schedule_meeting":
        try:
            group_tools = RecalloMCPTools(user_id=runtime.context.user_id)
            saved_group_names = await group_tools.list_participant_groups()
        except Exception:
            # Individual participant scheduling should remain available
            # even if the group lookup is temporarily unavailable.
            logger.exception("Could not load participant groups for request extraction.")

    group_context = (
        "\nSaved participant groups for this user:\n"
        + "\n".join(f'- "{name}"' for name in saved_group_names)
        if saved_group_names
        else "\nNo saved participant groups are available.\n"
    )

    previous_availability_context = (
        state.get("availability_context") or {}
    )

    context_note = (
        "\nPrevious availability context:\n"
        f"{previous_availability_context}\n"
        if previous_availability_context
        else ""
    )

    instructions = f"""
You are Recallo's meeting information extraction component.

Current local datetime: {local_now}
User timezone: {timezone}
Current intent: {intent}
{group_context}
{context_note}

Extract the information needed for the current request.

Rules:

1. Use the entire conversation history to resolve references.
2. Use the latest user message to identify changes.
3. Preserve previously supplied details when the user
   provides a follow-up such as a different time.
4. Use ISO 8601 timestamps with timezone offsets.
5. For a date-only calendar search, use 09:00 to 17:00
   in the user's timezone.
6. If a specific meeting time is requested, put that
   time in preferred_start_at.
7. For a meeting duration not specified by the user,
   use 30 minutes.
8. Do not invent participant email addresses.
9. If the user names one of the saved participant groups listed
   above, include that exact group name as an attendee display_name
   with email set to null. Do not invent or expand group members;
   the scheduling workflow will resolve the group into its saved participants.
10. For a participant search, extract a display name
    and/or email.
11. For RSVP synchronization, extract the Google
    Calendar event ID.
12. Return null for unavailable optional values.
13. If an essential value is missing, leave it null.
14. For check_availability, determine whether the user
    explicitly specified a time window.

15. Set time_window_specified to false when the user
    provides only a date, for example:
    "Show my available slots tomorrow."

16. Set time_window_specified to true when the user
    explicitly specifies a time preference.

17. Interpret these time-of-day preferences in the
    user's configured timezone:

    - Morning: 09:00–12:00
    - Afternoon: 12:00–17:00
    - Evening: 17:00–20:00

18. For an explicitly requested start time, populate
    preferred_start_at.

19. When the user responds to a previous availability
    clarification with only a time or time-of-day,
    preserve the date from the previous conversation.

20. Do not interpret the default 09:00–17:00 search
    window as an explicitly selected time preference.
"""

    messages = get_message_history(state)

    if not messages:
        return assistant_update(
            "Please provide the details of your request.",
            "awaiting_user_input",
        )

    client = AsyncOpenAI(
        api_key=settings.openai_api_key.get_secret_value()
    )

    try:

        response = await client.responses.create(
            model=settings.openai_model,
            instructions=instructions,
            input=messages,
            text={
                "format": {
                    "type": "json_schema",
                    "name": "recallo_meeting_extraction",
                    "strict": True,
                    "schema": MEETING_EXTRACTION_SCHEMA,
                }
            },
        )

        import json

        extracted = json.loads(response.output_text)

        # Always use the authenticated user's configured timezone.
        extracted["timezone"] = timezone

        # Respect an explicitly requested meeting time.
        preferred_start = extracted.get("preferred_start_at")

        if preferred_start:
            preferred_dt = parse_datetime(preferred_start)

            duration_minutes = int(
                extracted.get("duration_minutes") or 30
            )

            # Search two hours before and two hours after
            # the requested time.
            search_start = preferred_dt - timedelta(hours=2)

            search_end = (
                preferred_dt
                + timedelta(hours=2)
                + timedelta(minutes=duration_minutes)
            )

            extracted["availability_start_at"] = (
                search_start.isoformat()
            )

            extracted["availability_end_at"] = (
                search_end.isoformat()
            )

    finally:
        await client.close()

    meeting_request: MeetingRequest = {
        "title": extracted["title"],
        "description": extracted["description"],
        "timezone": extracted["timezone"],
        "duration_minutes": extracted["duration_minutes"],
        "availability_start_at": extracted["availability_start_at"],
        "availability_end_at": extracted["availability_end_at"],
        "preferred_start_at": extracted["preferred_start_at"],
        "time_window_specified": extracted["time_window_specified"],
        "attendees": extracted["attendees"],
    }

    event_id = extracted["event_id"]

    # --------------------------------------------------------
    # Validate required information
    # --------------------------------------------------------

    if intent == "schedule_meeting":

        if not meeting_request.get("title"):
            return assistant_update(
                "What would you like to name the meeting?",
                "awaiting_user_input",
                meeting_request=meeting_request,
            )

        if not meeting_request.get("attendees"):
            return assistant_update(
                "Who would you like to invite to the meeting?",
                "awaiting_user_input",
                meeting_request=meeting_request,
            )

    if intent in ("schedule_meeting", "check_availability"):

        search_start = safe_parse_datetime(
            meeting_request.get("availability_start_at")
        )

        search_end = safe_parse_datetime(
            meeting_request.get("availability_end_at")
        )

        if search_start is None or search_end is None:
            return assistant_update(
                "Which date or date range should I check "
                "for your meeting?",
                "awaiting_user_input",
                meeting_request=meeting_request,
                available_slots=[],
                selected_slot=None,
            )

        if search_end <= search_start:
            return assistant_update(
                "The requested date range is invalid. "
                "Please provide a valid start and end date.",
                "awaiting_user_input",
                meeting_request=meeting_request,
                available_slots=[],
                selected_slot=None,
            )

        if search_end - search_start > timedelta(days=7):
            return assistant_update(
                "Please provide a date range of seven days "
                "or less so I can find suitable meeting times.",
                "awaiting_user_input",
                meeting_request=meeting_request,
                available_slots=[],
                selected_slot=None,
            )
    if intent == "check_availability" and not meeting_request.get(
        "time_window_specified", False
    ):

        pending_context = {
            "status": "awaiting_time_preference",
            "search_start_at": meeting_request["availability_start_at"],
            "search_end_at": meeting_request["availability_end_at"],
            "timezone": timezone,
            "duration_minutes": meeting_request["duration_minutes"],
        }

        return assistant_update(
            "What time window would you prefer? "
            "You can choose morning, afternoon, "
            "or provide a specific time. "
            "I'll use 30 minutes unless you specify "
            "a different duration.",
            "awaiting_user_input",
            meeting_request=meeting_request,
            availability_context=pending_context,
            available_slots=[],
            selected_slot=None,
        )

    if intent == "resolve_participant":

        if not meeting_request.get("attendees"):
            return assistant_update(
                "Please provide the participant's name or email.",
                "awaiting_user_input",
                meeting_request=meeting_request,
            )

    if intent == "sync_rsvp" and not event_id:
        return assistant_update(
            "Please provide the Google Calendar event ID.",
            "awaiting_user_input",
        )

    logger.info(
        "Request details extracted for intent: %s",
        intent,
    )

    return {
        "meeting_request": meeting_request,
        "event_id": event_id,
        "workflow_status": "processing",
        "error_code": None,
        "error_message": None,
    }


# ============================================================
# PARTICIPANT RESOLUTION
# ============================================================

async def resolve_participants_node(
    state: RecalloState,
    runtime: Runtime[RecalloRuntimeContext],
) -> dict[str, Any]:
    """
    Resolve all meeting attendees using the user's directory
    and saved calendar attendee history.
    """

    meeting_request = state.get("meeting_request", {})
    attendees = meeting_request.get("attendees", [])

    if not attendees:
        return assistant_update(
            "I couldn't identify any participants. "
            "Please provide their names or email addresses.",
            "awaiting_user_input",
        )

    tools = RecalloMCPTools(
        user_id=runtime.context.user_id,
    )

    resolved: list[ParticipantReference] = []
    resolved_attendees: list[dict[str, str]] = []
    unresolved: list[str] = []
    seen_emails: set[str] = set()

    for attendee in attendees:
        display_name = attendee.get("display_name")
        email = attendee.get("email")

        if not display_name and not email:
            unresolved.append("Unknown participant")
            continue

        result = await tools.resolve_participant(
            display_name=display_name,
            email=email,
        )

        status = result.get("status")
        participant = result.get("participant", {})

        if status == "group_found":
            group = result.get("group", {})
            group_members = result.get("participants", [])
            if not group_members:
                unresolved.append(
                    f"The participant group '{group.get('name', display_name)}' has no members. "
                    "Add participants to the group before scheduling."
                )
                continue

            for member in group_members:
                member_email = str(member.get("email", "")).strip()
                email_key = member_email.casefold()
                if not member_email or email_key in seen_emails:
                    continue

                seen_emails.add(email_key)
                resolved.append({
                    "participant_id": member.get("id", ""),
                    "display_name": member.get("display_name") or member_email,
                    "email": member_email,
                    "source": "participant_group",
                    "resolution_status": "resolved",
                })
                resolved_attendees.append({
                    "display_name": member.get("display_name") or member_email,
                    "email": member_email,
                })
            continue

        if status == "found":
            email_key = str(participant.get("email", "")).casefold()
            if email_key and email_key in seen_emails:
                continue
            if email_key:
                seen_emails.add(email_key)

            resolved_participant = {
                "participant_id": participant["id"],
                "display_name": participant["display_name"],
                "email": participant["email"],
                "source": participant.get("source", ""),
                "resolution_status": "resolved",
            }

            resolved.append(resolved_participant)

            # Keep the meeting request synchronized with the
            # resolved participant information.
            resolved_attendees.append({
                "display_name": participant["display_name"],
                "email": participant["email"],
            })

        elif status in (
            "confirmation_required",
            "needs_confirmation",
        ):
            pending_email = (
                participant.get("email") or email
            )

            pending_name = (
                participant.get("display_name")
                or display_name
                or pending_email
            )

            if not pending_email:
                unresolved.append(
                    f"Please provide an email for {pending_name}."
                )
                continue

            pending = {
                "display_name": pending_name,
                "email": pending_email,
                "source": "user_provided",
            }

            return {
                "resolved_participants": resolved,
                "unresolved_participants": [],
                "pending_participant_confirmation": pending,
                "approval_request": {
                    "action": "confirm_participant",
                    "summary": (
                        f"Save {pending_name} "
                        f"({pending_email}) to your "
                        "Participant Directory?"
                    ),
                },
                "approval_decision": "pending",
                "workflow_status": "awaiting_approval",
            }

        elif status in ("ambiguous", "multiple_matches"):
            unresolved.append(
                f"Multiple possible matches for "
                f"{display_name or email}. Please provide an email."
            )

        else:
            unresolved.append(
                f"Could not resolve {display_name or email}. "
                "Please provide a valid email address."
            )

    if unresolved:
        return assistant_update(
            "\n".join(unresolved),
            "awaiting_user_input",
            resolved_participants=resolved,
            unresolved_participants=unresolved,
            pending_participant_confirmation=None,
        )

    # Update the original meeting request with resolved emails.
    updated_meeting_request = {
        **meeting_request,
        "attendees": resolved_attendees,
    }

    if state.get("intent") == "resolve_participant":
        participant_lines = [
            f"- {p['display_name']}: {p['email']}"
            for p in resolved
        ]

        return assistant_update(
            "I found the following participants:\n"
            + "\n".join(participant_lines),
            "completed",
            meeting_request=updated_meeting_request,
            resolved_participants=resolved,
            unresolved_participants=[],
        )

    return {
        "meeting_request": updated_meeting_request,
        "resolved_participants": resolved,
        "unresolved_participants": [],
        "pending_participant_confirmation": None,
        "workflow_status": "processing",
    }


# ============================================================
# HUMAN APPROVAL NODE
# ============================================================

async def request_approval_node(
    state: RecalloState,
    runtime: Runtime[RecalloRuntimeContext],
) -> dict[str, Any]:
    """
    Pause execution until the authenticated user
    explicitly approves or rejects an operation.

    This node does not execute the operation.
    """

    approval = state.get("approval_request")

    if not approval:
        return {
            "workflow_status": "failed",
            "error_code": "missing_approval_request",
            "error_message": "Approval details are missing.",
        }

    action = approval["action"]

    details = {
        "action": action,
        "summary": approval["summary"],
    }

    if action == "create_meeting_event":
        details["meeting_request"] = state.get(
            "meeting_request",
            {},
        )
        details["selected_slot"] = state.get(
            "selected_slot",
            {},
        )
        details["attendees"] = state.get(
            "resolved_participants",
            [],
        )

    elif action == "confirm_participant":
        details["participant"] = state.get(
            "pending_participant_confirmation",
            {},
        )

    # The interrupt suspends execution here.
    # No external operation has been performed yet.
    decision = interrupt({
        "type": "approval_required",
        **details,
    })

    approved = (
        isinstance(decision, dict)
        and decision.get("approved") is True
    )

    if not approved:
        return assistant_update(
            "The operation was not approved. "
            "No changes have been made.",
            "completed",
            approval_decision="rejected",
            approval_request=None,
            pending_participant_confirmation=None,
        )

    # A positive resume value alone is NOT authorization.
    # Only the trusted backend can supply this runtime grant.
    if action not in runtime.context.approved_actions:

        logger.warning(
            "Approval resume received without trusted grant: %s",
            action,
        )

        return assistant_update(
            "The approval could not be verified. "
            "No changes have been made.",
            "failed",
            approval_decision="rejected",
            approval_request=None,
            pending_participant_confirmation=None,
            error_code="approval_grant_missing",
        )

    return {
        "approval_decision": "approved",
        "workflow_status": "executing",
    }


# ============================================================
# CONFIRM PARTICIPANT
# ============================================================

async def confirm_participant_node(
    state: RecalloState,
    runtime: Runtime[RecalloRuntimeContext],
) -> dict[str, Any]:
    """
    Persist an unknown participant after approval.
    """

    pending = state.get(
        "pending_participant_confirmation"
    )

    if not pending:
        return {
            "workflow_status": "failed",
            "error_code": "missing_participant_confirmation",
        }

    if (
        state.get("approval_decision") != "approved"
        or "confirm_participant"
        not in runtime.context.approved_actions
    ):
        return {
            "workflow_status": "failed",
            "error_code": "participant_confirmation_not_authorized",
        }

    tools = RecalloMCPTools(
        user_id=runtime.context.user_id,
        approved_actions=runtime.context.approved_actions,
    )

    result = await tools.confirm_participant(
        display_name=pending["display_name"],
        email=pending["email"],
        source=pending["source"],
    )

    logger.info(
        "Participant confirmed and saved: %s",
        pending["email"],
    )

    return {
        "pending_participant_confirmation": None,
        "approval_request": None,
        "approval_decision": None,
        "workflow_status": "processing",
    }


# ============================================================
# CALENDAR AVAILABILITY
# ============================================================

async def check_availability_node(
    state: RecalloState,
    runtime: Runtime[RecalloRuntimeContext],
) -> dict[str, Any]:
    """
    Retrieve organizer calendar availability.

    Prioritize an explicitly requested meeting time.
    Return a maximum of five alternative suggestions.
    Require approval before creating meetings.
    """

    request = state.get("meeting_request", {})

    start_at = request.get("availability_start_at")
    end_at = request.get("availability_end_at")

    if not start_at or not end_at:
        return assistant_update(
            "Please provide a date or date range to check.",
            "awaiting_user_input",
            available_slots=[],
            selected_slot=None,
        )

    # Extract the preferred time BEFORE processing slots.
    preferred_start = request.get("preferred_start_at")

    preferred_dt = (
        safe_parse_datetime(preferred_start)
        if preferred_start
        else None
    )

    tools = RecalloMCPTools(
        user_id=runtime.context.user_id,
    )

    result = await tools.get_available_slots(
        start_at=start_at,
        end_at=end_at,
        meeting_duration_minutes=request.get(
            "duration_minutes",
            30,
        ),
        slot_interval_minutes=15,
        timezone=request.get(
            "timezone",
            runtime.context.timezone,
        ),
    )

    all_slots = result.get("slots", [])
    intent = state.get("intent")

    duration_minutes = int(
        request.get("duration_minutes") or 30
    )

    timezone_name = request.get(
        "timezone",
        runtime.context.timezone,
    )

    availability_context = {
        "status": "checked",
        "search_start_at": start_at,
        "search_end_at": end_at,
        "timezone": timezone_name,
        "duration_minutes": duration_minutes,
        "total_available_slots": len(all_slots),
        "checked_at": datetime.now(
            ZoneInfo(timezone_name)
        ).isoformat(),
    }

    # --------------------------------------------------------
    # Availability-only request
    # --------------------------------------------------------

    if intent == "check_availability":

        if not all_slots:
            return assistant_update(
                "I couldn't find any available times "
                "during that window. Would you like me "
                "to check another time range?",
                "completed",
                available_slots=[],
                selected_slot=None,
                availability_context=availability_context,
            )

        # Check an explicitly requested time.
        if preferred_dt is not None:

            matching_slot = next(
                (
                    slot
                    for slot in all_slots
                    if safe_parse_datetime(
                        slot.get("start_at")
                    ) == preferred_dt
                ),
                None,
            )

            if matching_slot is not None:

                response_text = (
                    f"Yes! You're available from "
                    f"{matching_slot['start_at']} to "
                    f"{matching_slot['end_at']}. "
                    "Would you like to schedule a meeting "
                    "at that time?"
                )

            else:

                response_text = (
                    "That exact starting time was not "
                    "found among the available 15-minute "
                    "starting-time options. Would you "
                    "like me to check another time?"
                )

        else:

            response_text = (
                f"I found {len(all_slots)} available "
                f"{duration_minutes}-minute starting times "
                "in your requested time window. "
                "What specific start time would you like "
                "me to check?"
            )

        return assistant_update(
            response_text,
            "completed",
            available_slots=[],
            selected_slot=None,
            availability_context=availability_context,
        )

    # --------------------------------------------------------
    # Meeting scheduling: preserve existing behavior
    # --------------------------------------------------------

    if not all_slots:
        return assistant_update(
            "I couldn't find any available meeting slots "
            "during the requested period.",
            "completed",
            available_slots=[],
            selected_slot=None,
        )

    # --------------------------------------------------------
    # Meeting scheduling
    # --------------------------------------------------------

    selected_slot = None

    # First, look through ALL available slots for the exact
    # requested start time. Do not limit the list beforehand.
    if preferred_dt is not None:

        for slot in all_slots:

            slot_start = safe_parse_datetime(
                slot.get("start_at")
            )

            if (
                slot_start is not None
                and slot_start == preferred_dt
            ):
                selected_slot = slot
                break

    # If the requested time is available, prepare approval.
    if selected_slot is not None:

        attendees = state.get(
            "resolved_participants",
            [],
        )

        attendee_summary = ", ".join(
            participant["display_name"]
            for participant in attendees
        )

        summary = (
            f"Schedule '{request['title']}' for "
            f"{selected_slot['start_at']} with "
            f"{attendee_summary}?"
        )

        return {
            "available_slots": [],
            "selected_slot": selected_slot,
            "approval_request": {
                "action": "create_meeting_event",
                "summary": summary,
            },
            "approval_decision": "pending",
            "workflow_status": "awaiting_approval",
        }

    # --------------------------------------------------------
    # No exact match: rank alternative slots
    # --------------------------------------------------------

    if preferred_dt is not None:

        all_slots.sort(
            key=lambda slot: abs(
                (
                    parse_datetime(slot["start_at"])
                    - preferred_dt
                ).total_seconds()
            )
        )

        response_text = (
            "Your requested time is unavailable. "
            "Here are the five closest available alternatives. "
            "Which one would you prefer?"
        )

    else:

        response_text = (
            "I found some available times. "
            "Which one would you prefer?"
        )

    suggested_slots = all_slots[:5]

    return assistant_update(
        response_text,
        "awaiting_user_input",
        available_slots=suggested_slots,
        selected_slot=None,
    )


# ============================================================
# MEETING CREATION
# ============================================================

async def create_meeting_node(
    state: RecalloState,
    runtime: Runtime[RecalloRuntimeContext],
) -> dict[str, Any]:
    """
    Execute meeting creation only after approval.

    The backend-issued runtime grant is checked again.
    """

    if (
        state.get("approval_decision") != "approved"
        or "create_meeting_event"
        not in runtime.context.approved_actions
    ):
        return {
            "workflow_status": "failed",
            "error_code": "meeting_creation_not_authorized",
        }

    request = state.get("meeting_request", {})
    slot = state.get("selected_slot", {})
    attendees = state.get("resolved_participants", [])

    approval_request = state.get("approval_request", {})

    if approval_request.get("action") != "create_meeting_event":
        return {
            "workflow_status": "failed",
            "error_code": "invalid_approval_action",
        }

    if (
        not request.get("title")
        or not slot.get("start_at")
        or not slot.get("end_at")
        or not attendees
    ):
        return {
            "workflow_status": "failed",
            "error_code": "meeting_details_incomplete",
        }

    invalid_attendees = [
        attendee
        for attendee in attendees
        if not attendee.get("email")
        or not attendee.get("display_name")
    ]

    if invalid_attendees:
        return {
            "workflow_status": "failed",
            "error_code": "invalid_meeting_attendees",
        }

    tools = RecalloMCPTools(
        user_id=runtime.context.user_id,
        approved_actions=runtime.context.approved_actions,
    )

    result = await tools.create_meeting_event(
        title=request["title"],
        start_at=slot["start_at"],
        end_at=slot["end_at"],
        timezone=request.get(
            "timezone",
            runtime.context.timezone,
        ),
        description=request.get("description"),
        attendees=[
            {
                "email": p["email"],
                "displayName": p["display_name"],
            }
            for p in attendees
        ],
    )

    logger.info(
        "Meeting created through MCP: %s",
        result.get("event_id"),
    )

    meet_url = result.get("google_meet_url")

    response_text = (
        f"Your meeting '{result['title']}' has been scheduled successfully.\n\n"
        f"Google Meet: {meet_url or 'Conference link pending'}\n"
        f"Calendar event: {result.get('html_link', '')}"
    )

    return assistant_update(
        response_text,
        "completed",
        created_meeting=result,
        approval_request=None,
        approval_decision=None,
    )


# ============================================================
# RSVP SYNCHRONIZATION
# ============================================================

async def sync_rsvp_node(
    state: RecalloState,
    runtime: Runtime[RecalloRuntimeContext],
) -> dict[str, Any]:
    """
    Synchronize Google Calendar attendee responses
    through the existing MCP operation.
    """

    event_id = state.get("event_id")

    if not event_id:
        return assistant_update(
            "Please provide the Google Calendar event ID.",
            "awaiting_user_input",
        )

    tools = RecalloMCPTools(
        user_id=runtime.context.user_id,
    )

    result = await tools.sync_attendee_responses(
        event_id=event_id,
    )

    attendee_lines = []

    for attendee in result.get("attendees", []):

        attendee_lines.append(
            f"- {attendee.get('email')}: "
            f"{attendee.get('rsvp_status')}"
        )

    response_text = (
        f"RSVP synchronization completed.\n"
        f"Attendees found: {result.get('attendee_count', 0)}\n"
        f"Records updated: {result.get('updated_count', 0)}\n\n"
        + ("\n".join(attendee_lines) if attendee_lines else "No attendee details returned.")
    )

    return assistant_update(
        response_text,
        "completed",
        rsvp_sync_result=result,
    )


__all__ = [
    "extract_request_details_node",
    "resolve_participants_node",
    "request_approval_node",
    "confirm_participant_node",
    "check_availability_node",
    "create_meeting_node",
    "sync_rsvp_node",
]
