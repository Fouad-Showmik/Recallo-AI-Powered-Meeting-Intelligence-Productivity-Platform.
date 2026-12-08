from mcp.server import MCPServer
from mcp.server.mcpserver import Context

from app.database.session import AsyncSessionLocal
from app.mcp_server.dependencies import get_authenticated_mcp_user
from app.services.meeting_memory_service import (
    search_meeting_memory as search_meeting_memory_service,
)


def register_transcript_tools(mcp: MCPServer) -> None:
    """Register transcript and persistent meeting-memory tools."""

    @mcp.tool()
    async def search_meeting_memory(
        ctx: Context,
        query: str,
        limit: int = 5,
    ) -> dict:
        """
        Search the authenticated user's previous meeting transcripts.

        Retrieve relevant discussions, technical decisions,
        project updates, and previous meeting context.
        """

        async with AsyncSessionLocal() as db:
            user, _ = await get_authenticated_mcp_user(ctx, db)

            results = await search_meeting_memory_service(
                db=db,
                owner_id=user.id,
                query=query,
                limit=limit,
            )

        return {
            "status": "success",
            "query": query,
            "result_count": len(results),
            "results": results,
        }
