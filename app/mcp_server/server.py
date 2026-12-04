from mcp.server import MCPServer

from app.core.config import settings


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


@mcp.tool()
def recallo_health_check():
    """
    Check whether the Recallo MCP server is operational.
    """
    return "Recallo MCP server is operational."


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


# Create the Streamable HTTP ASGI application.
app = mcp.streamable_http_app()