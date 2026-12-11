from uuid import UUID
from dataclasses import dataclass
from typing import Annotated, Literal, NotRequired, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph import add_messages


# ============================================================
# TYPE DEFINITIONS
# ============================================================

RequestIntent = Literal[
    "schedule_meeting",
    "check_availability",
    "resolve_participant",
    "sync_rsvp",
    "meeting_question",
    "analytics_overview",
    "meeting_frequency",
    "action_item_analytics",
    "productivity_report",
    "general_conversation",
    "unknown",
]

WorkflowStatus = Literal[
    "started",
    "processing",
    "awaiting_user_input",
    "awaiting_approval",
    "executing",
    "completed",
    "failed",
]

ApprovalAction = Literal[
    "confirm_participant",
    "create_meeting_event",
    "update_meeting_event",
    "delete_meeting_event",
]

ApprovalDecision = Literal[
    "pending",
    "approved",
    "rejected",
]

RSVPStatus = Literal[
    "accepted",
    "declined",
    "tentative",
    "needsAction",
    "unknown",
]


# ============================================================
# PARTICIPANT DATA
# ============================================================

# Participant information used during resolution
# and meeting scheduling.
class ParticipantReference(TypedDict, total=False):
    
    participant_id: str
    display_name: str
    email: str
    source: str

    resolution_status: Literal[
        "unresolved",
        "resolved",
        "ambiguous",
        "needs_confirmation",
    ]


# Attendee information associated with a meeting request.
class MeetingAttendee(TypedDict, total=False):

    participant_id: str
    display_name: str
    email: str


# ============================================================
# MEETING REQUEST DATA
# ============================================================

# Extracted meeting requirements from the user's request.
# Dates and times use ISO 8601 strings with timezone offsets.

class MeetingRequest(TypedDict, total=False):
    title: str
    description: str | None

    timezone: str
    duration_minutes: int
    time_window_specified: bool

    # Calendar search window
    availability_start_at: str
    availability_end_at: str

    # User's preferred meeting start
    preferred_start_at: str

    attendees: list[MeetingAttendee]


# ============================================================
# CALENDAR DATA
# ============================================================

# An available time slot returned by CalendarService.
class AvailableSlot(TypedDict):

    start_at: str
    end_at: str
    timezone: str

class AvailabilityContext(TypedDict, total=False):
    status: Literal[
        "awaiting_time_preference",
        "checked",
    ]

    search_start_at: str
    search_end_at: str
    timezone: str
    duration_minutes: int

    total_available_slots: int
    checked_at: str

# ============================================================
# HUMAN APPROVAL DATA
# ============================================================

# Describes an action that requires human approval.
# This is workflow information, NOT an authorization token.

class ApprovalRequest(TypedDict):

    action: ApprovalAction
    summary: str


class PendingParticipantConfirmation(TypedDict):
    display_name: str
    email: str
    source: Literal[
        "user_provided",
        "calendar_history",
    ]


# ============================================================
# MEETING EXECUTION RESULT
# ============================================================

# Result returned after creating or updating a meeting.

class MeetingExecutionResult(TypedDict, total=False):

    meeting_id: str
    event_id: str

    title: str
    status: str

    html_link: str
    google_meet_url: str

    conference_status: str


# ============================================================
# RSVP SYNCHRONIZATION RESULT
# ============================================================

class AttendeeRSVP(TypedDict, total=False):

    display_name: str | None
    email: str
    rsvp_status: RSVPStatus


class RSVPSyncResult(TypedDict, total=False):

    meeting_id: str
    event_id: str
    title: str

    attendee_count: int
    updated_count: int
    attendees_omitted: bool

    attendees: list[AttendeeRSVP]


# ============================================================
# GRAPH INPUT
# ============================================================

class RecalloInputState(TypedDict):
    """
    Data accepted as the initial input to the graph.

    The application constructs this input from the
    authenticated user's request.
    """

    messages: Annotated[list[AnyMessage], add_messages]


# ============================================================
# MAIN GRAPH STATE
# ============================================================

class RecalloState(TypedDict):

    # Conversation history.
    # add_messages appends new messages and handles
    # updates to existing messages by message ID.
    messages: Annotated[list[AnyMessage], add_messages]

    # --------------------------------------------------------
    # Request information
    # --------------------------------------------------------

    request_text: NotRequired[str]

    intent: NotRequired[RequestIntent]
    intent_confidence: NotRequired[float]

    # --------------------------------------------------------
    # Meeting request information
    # --------------------------------------------------------

    meeting_request: NotRequired[MeetingRequest]

    # --------------------------------------------------------
    # Participant resolution
    # --------------------------------------------------------

    resolved_participants: NotRequired[
        list[ParticipantReference]
    ]

    unresolved_participants: NotRequired[list[str]]

    # --------------------------------------------------------
    # Calendar availability
    # --------------------------------------------------------

    available_slots: NotRequired[list[AvailableSlot]]

    selected_slot: NotRequired[AvailableSlot]

    availability_context: NotRequired[AvailabilityContext | None]

    # --------------------------------------------------------
    # Human approval workflow
    # --------------------------------------------------------

    approval_request: NotRequired[ApprovalRequest | None]

    approval_decision: NotRequired[ApprovalDecision | None]

    # --------------------------------------------------------
    # Meeting execution
    # --------------------------------------------------------
    pending_participant_confirmation: NotRequired[
    PendingParticipantConfirmation | None
    ]

    event_id: NotRequired[str]

    created_meeting: NotRequired[MeetingExecutionResult]

    # --------------------------------------------------------
    # RSVP synchronization
    # --------------------------------------------------------

    rsvp_sync_result: NotRequired[RSVPSyncResult]

    # --------------------------------------------------------
    # Assistant response
    # --------------------------------------------------------

    response_text: NotRequired[str]

    # --------------------------------------------------------
    # Workflow tracking
    # --------------------------------------------------------

    workflow_status: NotRequired[WorkflowStatus]

    # --------------------------------------------------------
    # Error handling
    # --------------------------------------------------------

    error_code: NotRequired[str | None]
    error_message: NotRequired[str | None]


# ============================================================
# RUNTIME CONTEXT
# ============================================================

@dataclass(frozen=True, slots=True)
class RecalloRuntimeContext:
    """
    Trusted, invocation-specific application context.

    Constructed by the backend, never directly from
    untrusted user input.
    """

    user_id: UUID

    timezone: str = "Asia/Dhaka"

    request_id: str | None = None

    # Only the backend can populate these grants after
    # verifying explicit user approval.
    approved_actions: frozenset[str] = frozenset()
