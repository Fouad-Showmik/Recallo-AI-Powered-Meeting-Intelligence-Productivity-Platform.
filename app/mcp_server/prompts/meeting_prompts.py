from mcp.server import MCPServer


def register_meeting_prompts(mcp: MCPServer) -> None:
    """Register meeting briefing and Meeting Memory prompt suggestions."""

    @mcp.prompt(
        name="prepare_meeting_briefing",
        title="Prepare a meeting briefing",
        description="Prepare a briefing from relevant previous meeting context.",
    )
    def prepare_meeting_briefing(
        meeting_title: str,
        participants: str = "Not specified",
    ) -> str:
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

Use available Recallo meeting context when it is provided.
Do not invent information that is not available.
""".strip()

    @mcp.prompt(
        name="meeting_memory_project_decisions",
        title="What decisions did we make about the project?",
        description="Search saved meeting discussions for project decisions.",
    )
    def meeting_memory_project_decisions() -> str:
        return "What decisions did we make about the project?"

    @mcp.prompt(
        name="meeting_memory_action_owners",
        title="Who committed to the next steps?",
        description="Search saved meeting discussions for commitments and owners.",
    )
    def meeting_memory_action_owners() -> str:
        return "Who committed to the next steps?"

    @mcp.prompt(
        name="meeting_memory_previous_problems",
        title="What problems came up in previous meetings?",
        description="Search previous meetings for discussed problems and blockers.",
    )
    def meeting_memory_previous_problems() -> str:
        return "What problems came up in previous meetings?"
