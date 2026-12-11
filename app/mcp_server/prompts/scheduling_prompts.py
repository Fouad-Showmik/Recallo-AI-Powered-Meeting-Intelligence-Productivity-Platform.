from mcp.server import MCPServer


def register_scheduling_prompts(mcp: MCPServer) -> None:
    """Register the suggested prompts displayed in the Recallo Assistant."""

    @mcp.prompt(
        name="assistant_schedule_project_meeting",
        title="Schedule a 30-minute project meeting next week",
        description="Start a meeting-scheduling request in Recallo.",
    )
    def assistant_schedule_project_meeting() -> str:
        return "Schedule a 30-minute project meeting next week."

    @mcp.prompt(
        name="assistant_check_availability",
        title="Check my availability tomorrow",
        description="Ask Recallo to check your connected calendar.",
    )
    def assistant_check_availability() -> str:
        return "Check my availability tomorrow."

    @mcp.prompt(
        name="assistant_recent_meeting_decisions",
        title="What decisions were made in my recent meetings?",
        description="Ask Recallo about decisions from previous meetings.",
    )
    def assistant_recent_meeting_decisions() -> str:
        return "What decisions were made in my recent meetings?"
