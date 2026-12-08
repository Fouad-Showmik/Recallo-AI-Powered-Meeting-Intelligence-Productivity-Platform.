from mcp.server import MCPServer

from app.core.config import settings

from app.mcp_server.tools.participant_tools import (
    register_participant_tools,
)

from app.mcp_server.tools.calendar_tools import (
    register_calendar_tools,
)
from app.mcp_server.tools.transcript_tools import (
    register_transcript_tools,
)
from app.mcp_server.tools.analytics_tools import (
    register_analytics_tools,
)

mcp = MCPServer(
    settings.app_name,
    instructions=(
        "Recallo is an AI-powered meeting intelligence "
        "and productivity platform. It provides capabilities "
        "for meeting scheduling, participant management, "
        "transcript processing, meeting intelligence, "
        "persistent meeting memory and productivity analytics."
    ),
)


# Basic health-check tool.
@mcp.tool()
def recallo_health_check():
    """
    Check whether the Recallo MCP server is operational.
    """
    return "Recallo MCP server is operational."


# Workspace resource.
@mcp.resource("recallo://workspace/overview")
def workspace_overview():
    """
    Provide an overview of the Recallo workspace.
    """
    return """
    Recallo Workspace

    Capabilities:
    - Intelligent meeting scheduling
    - Participant directory
    - Google Calendar integration
    - TranscripTonic transcript ingestion
    - Meeting summaries
    - Decision extraction
    - Action-item tracking
    - Persistent meeting memory
    - Productivity analytics
    """


# Meeting briefing prompt.
@mcp.prompt(title="Prepare a meeting briefing")
def prepare_meeting_briefing(
    meeting_title: str,
    participants: str = "Not specified",
):
    """
    Generate instructions for preparing a meeting briefing.
    """
    return f"""
    Prepare a meeting briefing for:

    Meeting: {meeting_title}
    Participants: {participants}

    Include:
    1. Meeting objectives
    2. Relevant previous discussions
    3. Outstanding action items
    4. Important previous decisions
    5. Suggested discussion points

    Do not invent information that is not available.
    """


# Register application tools.
register_participant_tools(mcp)
register_calendar_tools(mcp)
register_transcript_tools(mcp)
register_analytics_tools(mcp)
# Streamable HTTP ASGI application.
app = mcp.streamable_http_app()