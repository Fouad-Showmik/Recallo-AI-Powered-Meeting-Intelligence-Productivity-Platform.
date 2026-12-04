from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import text

from app.database.session import engine


router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check(request: Request):
    """Check Recallo application dependencies."""

    try:
        # Check PostgreSQL.
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        # Check MCP server.
        mcp_manager = request.app.state.mcp_manager
        tools = await mcp_manager.list_tools()

        return {
            "status": "healthy",
            "application": "Recallo",
            "database": "connected",
            "mcp_server": "connected",
            "available_mcp_tools": [
                tool.name for tool in tools
            ],
        }

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="One or more Recallo dependencies are unavailable.",
        ) from exc