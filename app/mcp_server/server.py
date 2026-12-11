from mcp.server import MCPServer

from app.core.config import settings
from app.mcp_server.prompts.meeting_prompts import register_meeting_prompts
from app.mcp_server.prompts.scheduling_prompts import register_scheduling_prompts
from app.mcp_server.resources.meeting_resources import register_meeting_resources
from app.mcp_server.resources.transcript_resources import register_transcript_resources
from app.mcp_server.tools.analytics_tools import register_analytics_tools
from app.mcp_server.tools.calendar_tools import register_calendar_tools
from app.mcp_server.tools.participant_tools import register_participant_tools
from app.mcp_server.tools.transcript_tools import register_transcript_tools


mcp = MCPServer(
    settings.app_name,
    instructions=(
        "Recallo is an AI-powered meeting intelligence "
        "and productivity platform. It provides capabilities "
        "for meeting scheduling, participant management, "
        "transcript processing, meeting intelligence, "
        "persistent meeting memory and productivity analytics. "
        "Use the semantic meeting-memory search tool for retrieval, "
        "and read the authenticated meeting/transcript resources "
        "when detailed context is required. Reusable UI suggestions "
        "and meeting templates are available as MCP prompts."
    ),
)


# Basic health-check tool.
@mcp.tool()
def recallo_health_check():
    """Check whether the Recallo MCP server is operational."""
    return "Recallo MCP server is operational."


# Public, non-user-specific workspace overview.
@mcp.resource("recallo://workspace/overview")
def workspace_overview():
    """Provide an overview of the Recallo workspace."""
    return """
Recallo Workspace

Capabilities:
- Intelligent meeting scheduling
- Participant directory and groups
- Google Calendar integration
- TranscripTonic transcript ingestion
- Meeting summaries and decisions
- Action-item tracking
- Persistent meeting memory
- Productivity analytics
"""


# Register read-only, user-scoped meeting and transcript resources.
register_meeting_resources(mcp)
register_transcript_resources(mcp)

# Register centrally managed prompt templates and UI suggestions.
register_scheduling_prompts(mcp)
register_meeting_prompts(mcp)


# Register application tools.
register_participant_tools(mcp)
register_calendar_tools(mcp)
register_transcript_tools(mcp)
register_analytics_tools(mcp)
# Streamable HTTP ASGI application.
app = mcp.streamable_http_app()